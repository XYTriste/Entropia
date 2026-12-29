# 自动排考如何生成一份草案

引擎以第一阶段提交 `8bbc740` 为基准，接口与页面已对照第二阶段工作区。范围从 [排考入口](../app/routers/scheduler.py#L129-L157) 到 [保存草稿](../app/routers/scheduler.py#L451-L474)，仅用源码和仓库内的模拟案例说明行为。

**结论**　引擎先按人数和时段顺序贪心排课、分教室和监考，再用 OR-Tools 调整固定监考，最后重排巡考。[`success=true`](../app/engine/scheduler.py#L625-L640) 只表示已记录的问题里没有被判为严重的条目。即使返回成功，仍可能出现[同班撞考、考场漏配监考、AB 卷重叠和跨周漏计](../tests/test_scheduler_constraints.py#L39-L92)。

**第二阶段的变化**　[版本接口](../app/routers/scheduler.py#L514-L595)保留草稿，独立校验未完成前阻止发布、回滚、删除正式或归档版本。现行考表只读。未校验时冲突数量为空。详见[权限与操作范围](access-control.md)。

## 1. 哪些数据进入排考

| 输入 | 实际处理与影响 |
| --- | --- |
| 课程范围 | [页面](../app_react/src/pages/SchedulerView.tsx#L252-L259)拦截空选择。直接调用 `POST /api/scheduler/run` 时，[省略或传空数组](../app/routers/scheduler.py#L69-L94)都会选全部启用课程。仅 [`public_only` 和 `major_only`](../app/routers/scheduler.py#L228-L234) 会再过滤，其他字符串都保留原范围。过滤后没有可排课程会停止，避免生成空范围草稿。 |
| 考生和资源 | [加载](../app/routers/scheduler.py#L69-L94)启用的教室、教师和课程关联班级，按[班级登记人数](../app/routers/scheduler.py#L293-L330)汇总，未逐个核对学生选课。引擎[重新建立占用表](../app/engine/scheduler.py#L179-L192)，[调用方](../app/routers/scheduler.py#L339-L351)未传既有安排。只排专业课时，先前公共课占用不会自动保留。 |
| 日历 | [时段生成](../app/routers/time_slots.py#L83-L146)从周一开始，每周 5 天、每天 T1–T4，共 1–4 周。只有模板不能排考。已有带日期时段时，[运行接口](../app/routers/scheduler.py#L163-L218)核对起始周一、周数、每个工作日和节次，拒绝与显式请求不符的日历。[React 页面](../app_react/src/pages/SchedulerView.tsx#L269-L296)运行前再次核对，等同请求复用原时段。 |
| 公共课指定时间 | [模板映射](../app/routers/scheduler.py#L274-L304)按星期和节次取最早匹配的真实时段。若直接指定真实时段 ID 则沿用。[引擎](../app/engine/scheduler.py#L666-L675)按该 ID 排考，未用 `dept_assigned_date` 再校验日期。两周都有周一 T1 时，模板会指向第一周。 |

## 2. 课程和教室怎么选

1. **公共课先排。** 按[关联班级总人数降序](../app/engine/scheduler.py#L179-L186)处理，缺指定时段或时段不存在会报错。同一时段可排多门公共课，各自使用空闲教室。[容量预检](../app/engine/scheduler.py#L226-L281)按 AB 两卷各占向上取整的一半估算，即使记录容量不足，下一轮仍会尝试分配。最终分组人数可能不等。
2. **专业课找第一个可用位置。** [先排除公共课占用的整个时段](../app/engine/scheduler.py#L295-L323)，即使仍有教室空闲。再按人数降序逐课扫描时段 ID。[普通卷](../app/engine/scheduler.py#L429-L481)找到能分教室且能创建考试的时段就停止。不同专业课可在同一时段用不同教室，未检查参加的班级是否重叠，也不回溯重排先前课程。
3. **AB 分卷以班为单位。** 默认[动态规划](../app/engine/ab_split.py#L41-L102)让 A 卷人数尽量接近且不超过一半，余班归 B。只有一个班时 B 为空。启用[同专业集中偏好](../app/engine/ab_split.py#L124-L178)后，按专业人数从大到小放入较小组，两组人数差超过总人数的容差比例就退回动态规划。分卷后，班级仍可在同一卷内拆到不同教室。
4. **连排依赖主键。** 业务预期是同一日期的 [T1/T2 或 T3/T4](../app/engine/models.py#L82-L98)。[专业课](../app/engine/scheduler.py#L312-L345)只尝试 ID 除以 4 余 1 或 3、且下一 ID 可用的组合。[公共课](../app/engine/scheduler.py#L704-L710)不满足条件或下一 ID 缺失时，B 卷沿用 A 卷时段。ID 有偏移或缺口就可能与日历不符。
5. **先整班，后拆班。** [分配器](../app/engine/classroom_alloc.py#L74-L152)排除停用或本时段已占教室，按大班优先、空教室优先、余座多优先选择。楼栋规则影响初始顺序，候选评分相同时才优先。每间最多容纳同一场考试的两个班，人数不能超容量。[整班放不下](../app/engine/classroom_alloc.py#L157-L205)才尝试近似均分到 2 或 3 间。例如 50 人面对 40 座和 10 座两间教室，算法只试 25＋25，可能错过 40＋10 这一可行安排。

## 3. 监考如何分配，哪些规则会放宽

| 阶段 | 实际约束和偏好 |
| --- | --- |
| 固定监考初排 | [先排除本时段已占教师](../app/engine/scheduler.py#L1031-L1068)，[专任优先](../app/engine/teacher_alloc.py#L174-L207)，再按已排场次少、上次被选较早、日期连续性好排序。每室默认 2 人。[剩余场次总和不足](../app/engine/teacher_alloc.py#L259-L280)时普通教室目标降至 1 人，阶梯教室目标至少 2 人。剩余场次总和会高估同一时段能到场的人数。 |
| 资源不足 | [先放宽专任教师天数，再用兼任教师](../app/engine/teacher_alloc.py#L313-L381)。无人可选时停止补该室。只有[整场没分到固定监考](../app/engine/scheduler.py#L1066-L1068)才直接拒绝建场。某一间零人也可能继续。 |
| OR-Tools 重分 | [主流程确实调用 CP-SAT](../app/engine/scheduler.py#L486-L492)。它按[已有固定人数](../app/engine/teacher_rebalance.py#L42-L69)建模，零人考场没有岗位。求得的方案须[保持各室已有岗位数、同一教师同一时段最多一岗、固定场次不超个人上限，启用时限制星期数](../app/engine/teacher_rebalance.py#L78-L141)。[最小化](../app/engine/teacher_rebalance.py#L146-L207)固定场次极差 × 100 ＋ 相对初排新增的教师出勤星期数 × 15。无可行解或超时未获解时保留初排。专任优先和日期连续偏好可能被覆盖。 |
| 巡考定稿 | 初排会[按教室名分组](../app/engine/teacher_alloc.py#L573-L591)。固定岗重分后[重新选择巡考](../app/engine/scheduler.py#L523-L575)，同一星期、同一半天共用一组，排除该半天的固定监考和已满场次者，优先兼任、负载较低者。此轮未检查最大天数，[回填](../app/engine/scheduler.py#L602-L620)也丢失初排分组。半天[零人报错，人数不足但有人仅警告](../app/engine/scheduler.py#L1491-L1501)。 |

[主引擎导入的约束与总目标](../app/engine/scheduler.py#L24-L57)未在排课流程中建模求解。例如代码库定义了[同班同段至多一场](../app/engine/constraints.py#L504-L531)，但实际选时段没有调用它。[总目标函数](../app/engine/objectives.py#L421-L438)也未参与此次优化。不能据此认为整张课表已经过全局可行性验证。

### 教师场次为何对不上

- [固定岗重分](../app/engine/teacher_rebalance.py#L93-L141)按时段 ID 限制同时上岗，按星期统计天数。[巡考](../app/engine/scheduler.py#L539-L575)按星期和半天记一次，再[复制到各节](../app/engine/scheduler.py#L1426-L1452)。两个不同周一的上午可能只扣一次配额。
- 第一阶段旧发布逻辑（`8bbc740` 的 `app/routers/scheduler.py` 第 590–639 行，第二阶段已停用）写入教师场次时，固定岗按时段 ID 去重，巡考按星期和半天去重。[导出统计表](../app/services/export_service.py#L505-L537)却把两种角色都按时段 ID 收集，列按星期和节次合并。[总计](../app/services/export_service.py#L592-L616)与明细因此可能不同。例如同一人巡考周一 T1、T2，写入计 1，导出总计可能为 2。建议统一按真实日期核算出勤，固定岗按节、巡考按半天。

## 4. 页面、接口与结果解读

| 项目 | 使用时要注意 |
| --- | --- |
| 运行参数 | [页面](../app_react/src/pages/SchedulerView.tsx#L435-L450)、[运行](../app/routers/scheduler.py#L52-L61)与[配置接口](../app/routers/scheduler.py#L605-L617)仅接受 1–2 人。[运行请求](../app_react/src/pages/SchedulerView.tsx#L284-L296)未传求解时间，后端[写定 300 秒](../app/routers/scheduler.py#L261-L271)，仅[重分固定岗](../app/engine/scheduler.py#L486-L492)用到，实际最多 30 秒。 |
| 配置优先级 | [运行参数优先于最近保存的配置](../app/routers/scheduler.py#L245-L261)。巡考人数、分组、教室优先级和 AB 偏好只读已保存值或默认值。React 页面修改巡考人数或 AB 偏好后，需先[保存配置](../app_react/src/pages/SchedulerView.tsx#L261-L267)。无配置时 [GET 返回 3 天](../app/routers/scheduler.py#L621-L650)，若运行也未指定，[引擎取不同星期数减 1，至少 2 天](../app/engine/scheduler.py#L195-L201)，标准五天得到 4 天。 |
| 草稿和场数 | 预检失败也可能返回 [`code=0` 且任务为 `failed`](../app/routers/scheduler.py#L147-L161)。引擎正常返回后，即使存在严重问题也会[保存草稿](../app/routers/scheduler.py#L435-L474)。`exams_scheduled` 对 [AB 合并计 1](../app/engine/scheduler.py#L406-L419)，快照按两卷保存。 |
| 问题提示 | [严重性靠文字匹配](../app/engine/scheduler.py#L625-L634)。临时放宽天数、固定岗改用兼任、巡考不足和排满策略违规可带警告成功，反向的[巡考改用专任](../app/engine/teacher_alloc.py#L552-L557)却可能判失败。后端返回问题文本列表，[新版页面](../app_react/src/components/EngineNotes.tsx)保留原始提示，并显示未校验。[资源报告](../app/engine/scheduler.py#L1523-L1551)是汇总估算，不能证明每班、每室、每名教师均合规。 |

## 5. 用四个例子验收修复

基准版本把以下错误标为严格预期失败（`xfail`）。验收应逐条检查最终明细，并在修复后去掉对应标记。

| 仓库内模拟案例 | 应满足的结果 |
| --- | --- |
| [20 人同班参加两门专业课](../tests/test_scheduler_constraints.py#L39-L49) | 两门都安排，且时段不重叠。 |
| [同段三室分别有 28、12、12 名学生](../tests/test_scheduler_constraints.py#L52-L65) | 每间都有两位不同的固定监考，否则明确报错。 |
| [周一 T1 的 ID 从 21 换成 22](../tests/test_scheduler_constraints.py#L68-L80) | 两次都应安排 A 在 T1、B 在同日 T2。 |
| [两周各有一场周一 T1](../tests/test_scheduler_constraints.py#L83-L92) | 每天需两名固定、两名巡考，合计 8 人次。6 人各限一场时必须报资源不足。 |
