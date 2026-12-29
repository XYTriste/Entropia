# 排考数据库初始化与旧库升级

在 `exam-scheduler` 根目录运行以下命令。使用专用 PostgreSQL 数据库。已有库应先暂停写入，完成全库备份，并在独立恢复副本演练升级。应用内的 SQL 导出只含部分业务数据，不能用于完整还原。不要把真实连接信息放入仓库。

## 数据库选择规则

API、初始化、在线 Alembic 和示例生成脚本共用 [连接解析函数](../app/db_url.py)。进程提供了主机或任一连接地址时仅使用进程变量，缺少这些配置才读取项目根目录的 `.env`。避免跨来源混用账号和库名。

- **本机运行**可配置 `SCHEDULER_DATABASE_SYNC_URL` 和 `SCHEDULER_DATABASE_URL`。只提供一条时，另一条根据驱动推导。两条地址可使用不同账号，主机、端口和库名须一致，两个账号也应指向相同 schema。显式 URL 中的特殊字符需按 URL 规则编码。
- **容器运行**设置 `SCHEDULER_DATABASE_HOST=db` 后优先使用独立字段 `POSTGRES_USER`、`POSTGRES_PASSWORD`、`POSTGRES_DB`，端口取 `SCHEDULER_DATABASE_PORT`，默认为 5432。密码字段填写原始值，交由 SQLAlchemy 构造连接。每个字段需来自同一配置来源。
- **离线检查**可执行 `python -m alembic upgrade head --sql`。该命令生成从空库到最新结构的 PostgreSQL SQL，无需配置连接，也不会识别已有库。不要把这份空库建表 SQL 应用到已有数据库。

## 空库和已登记版本的库

```sh
python scripts/init_db.py --check
python scripts/init_db.py
python -m alembic current
python -m alembic check
```

- `--check` 只读。空库返回空库提示。已有版本的库列出当前 Alembic 修订号，未核实表结构时不能仅凭该编号判断数据完好。
- 初始化脚本使用同一连接和事务，执行 `upgrade head` 并补齐周一至周五的 T1–T4 模板。可以顺序重复运行，请避免并行初始化。保留已生成的日期时段和现有模板的时间，不重排、不发布。模板重复或编码错误会停止。网页只能在没有日历和安排时补齐模板，不能代替数据库迁移。
- `python -m alembic current` 核对版本，`python -m alembic check` 比对数据库与 ORM 的可检测差异。版本已登记的旧库可直接使用初始化脚本。仅运行 `python -m alembic upgrade head` 会创建或更新结构，不会填充模板。
- Docker 中可在上述命令前加 `docker compose exec api`。首次部署应在开放业务写入之前完成初始化。

版本图保留了现有迁移号。新增前置基线 `48a7f01ce0b2` 固化了首次迁移需要的 16 张表、7 个 PostgreSQL 枚举和相应外键与索引。已登记版本的库不会重新创建这些表。

```text
48a7f01ce0b2 → 1a529a0f1cbd → 971e7b161b7c ┬→ 6884e3d3c637 ┐
                                         └→ 9b84789eae36 ┴→ a3957421712f → 7e1f43d88b20 → 3c93963b39ea
```

## 排考任务与升级顺序

迁移 `3c93963b39ea` 新增 `schedule_tasks` 表，保存提交账号、请求参数、执行阶段、进度、心跳和结果摘要。`schedule_task_requests` 表将同一任务的多个重试编号绑定到原任务，详见[后台排考](background-jobs.md)。升级不会补建历史任务，也不会修改原有批次、版本、发布指针或考表。旧服务的内存任务无法迁入，停机前应等待正在运行的排考结束并核实草稿。

1. 暂停提交新任务和其他业务写入，确认任务已结束后停止 API 和已有的任务进程。保留数据库服务，完成备份及恢复演练。
2. 在恢复副本上按前述流程升级，确认 `python -m alembic current` 显示 `3c93963b39ea (head)`，`python -m alembic check` 没有待执行的结构变更。首次从前一版本升级时任务表应为空。重复运行初始化不会清除已有任务。
3. 核对现行考表和批次指针，在副本验证新任务提交、查询及完成后，再按同样步骤升级目标库。确保 API 和处理任务的进程连接同一数据库和 schema，结构升级后再恢复服务。

任务编号全局唯一，同一账号的非空请求键不能重复。活动键用于阻止并发重复任务，任务结束后会释放。调查排队和运行状态时可使用下面的只读查询，无需读取请求参数和结果内容。

```sql
SELECT job_id, status, stage, progress, created_at, started_at, heartbeat_at, finished_at
FROM schedule_tasks
ORDER BY id DESC
LIMIT 20;
```

降级到 `7e1f43d88b20` 会删除任务和请求记录两张表及其中的数据，保留批次和考表。降级测试仅在隔离测试库执行。生产恢复应依靠经验证的全库备份。

## 考试批次与旧考表核对

迁移 `7e1f43d88b20` 新增 `exam_periods`、时段所属批次，以及版本的批次、父版本、基准修订号、操作人、原因、类型和输入快照字段。

- 当所有带日期时段整体构成从周一开始的连续 1–4 周，周一至周五每天恰好有 T1–T4 各一条、星期与日期相符、起止时间符合 `HH:MM` 且按节次排列无重叠时，迁移将它们归入一个批次。原时段编号、时间、考试与巡考引用保持不变，周模板的 `period_id` 始终为空。
- 如果旧日历残缺、存在重复、间断或时间冲突，所有旧日期记录都保留且 `period_id` 为空。请核对备份、实际考试日期和引用关系，不能通过删除部分时段或强行指定批次来消除差异。
- 旧版本保留原状态和快照，新字段留空。新批次的 `revision` 初始为 0，`active_version_id` 留空。历史“已发布”标记不能证明旧考表已经核验。若系统提示现行考表或批次指针不一致，应先核对原始考表和工作量，保留历史数据，暂停发布。

升级后可用只读查询核对时段归属。每个完整批次应有 `20 × weeks` 个带日期时段，第二条查询列出待核查的旧日期记录。

```sql
SELECT p.id, p.start_date, p.weeks, p.active_version_id, p.revision, COUNT(t.id) AS dated_slots
FROM exam_periods p
LEFT JOIN time_slots t ON t.period_id = p.id AND t.exam_date IS NOT NULL
GROUP BY p.id, p.start_date, p.weeks, p.active_version_id, p.revision
ORDER BY p.start_date;

SELECT id, exam_date, day_of_week, slot_code, start_time, end_time
FROM time_slots
WHERE exam_date IS NOT NULL AND period_id IS NULL
ORDER BY exam_date, slot_code, id;
```

登录后通过 `GET /api/time-slots/periods` 查看批次，`GET /api/time-slots/?period_id=1` 查询指定批次与周模板。缺省优先显示有生效版本的批次，否则显示最早批次。若尚无批次，可查看未归属的旧时段。重复提交完全相同的生成请求会复用原时段。管理员可在 `POST /api/time-slots/generate` 中显式指定 `new_period: true` 创建日期不重叠的批次，新建不会切换现行考表。

## 无版本号的旧库

旧版 `create_all` 可能创建过业务表，却没有写入 `alembic_version`。直接运行初始化会拒绝覆盖现有表。请在独立恢复副本中演练下列步骤。

1. 对副本运行 `python scripts/init_db.py --check`。脚本检查 Alembic 可比对的表、字段、索引、约束、主键和 PostgreSQL 枚举。它不验证所有触发器、服务器端默认值或业务数据。若出现未知差异，请保留旧库并核对建库历史、实际结构与数据，勿直接执行 `stamp head`。
2. 只在核对后选择与提示匹配的一条命令。脚本会再次检查结构和版本，再登记该版本并升级。

| 旧库结构 | 核对后的接管命令 |
| --- | --- |
| 有日期和最大监考天数，尚无 AB 卷专业偏好、容忍度及考试批次 | `python scripts/init_db.py --adopt 6884e3d3c637` |
| 已有 AB 卷偏好与容忍度，尚无考试批次和版本来源字段 | `python scripts/init_db.py --adopt a3957421712f` |
| 已有完整考试批次和版本来源字段，尚无排考任务表 | `python scripts/init_db.py --adopt 7e1f43d88b20` |
| 已有考试批次、版本来源字段和完整的任务及请求记录两张表，与当前结构匹配 | `python scripts/init_db.py --adopt 3c93963b39ea` |

3. 执行 `python -m alembic current` 和 `python -m alembic check`。核对原有配置、教师场次、考试日期、考场分班、监考、巡考和历史版本快照。旧配置的新增 AB 卷偏好默认关闭，容忍度为 0.15。已有日期时段应保持不变，模板应恰好 20 条。通过后在停写窗口按相同流程升级目标库。
4. 若迁移失败，先检查 PostgreSQL 事务是否回滚。若升级后发现业务差异，应保持停写，恢复备份到独立库并核对后切换。**禁止使用 `downgrade base` 恢复业务数据**，该操作会删除基线表和枚举。

## 迁移回归

```sh
python -m pytest -q tests/test_database_config.py tests/test_migrations.py tests/test_exam_periods.py
```

默认使用 SQLite 内存库，并离线生成 PostgreSQL SQL。运行 PostgreSQL 实例测试时，请显式把 `SCHEDULER_TEST_POSTGRES_URL` 设置为独立测试库的同步连接，测试账号需要创建 schema 的权限。测试仅在随机 schema 中执行，事务结束后回滚，不读取应用的数据库地址作为测试目标。

用例覆盖空库建表、空测试结构降级与重建、保留已有配置的分支升级、四种无版本结构的识别与接管、拒绝不完整结构、模板补齐与重复初始化。另有模拟已发布考表的回归用例，逐表核对原有日期、自定义时段、考生、班级、考试、考场、监考、巡考、版本快照和审计记录。批次用例验证完整旧日历归属、残缺日历只读、权限、复用与日期重叠保护。任务用例验证去重约束、进度范围、重复初始化保留队列以及升级和降级保留已发布考表。新迁移应追加修订，若要扩展无版本旧库支持，请同时维护接管规则及对应回归样例。
