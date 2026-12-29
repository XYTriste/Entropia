# 考试批次、版本与撤销

系统保留一套现行考表。一个批次对应一段独立的考试日历，可以有多个草稿和历史版本。另建批次和生成草稿都不会改变正式安排。只有管理员显式发布、回滚或调整时，系统才会切换现行考表。

## 第一次使用

1. 新库先按[迁移指南](migrations.md)建表。已有数据时，先备份并在隔离恢复副本上迁移到 `3c93963b39ea`。不要直接用新服务写入尚未升级的数据库。
2. 核对课程和班级、学生人数、教师上限、教室和公共课指定时段。先生成周一开始的日历，再试排全部启用课程。新批次共用基础资料。指定旧批次真实时段的公共课不能自动改期，使用周模板的公共课才会映射到新批次的首周。
3. 检查版本号、考试日期、试卷、考场、逐班人数、监考和巡考。先看 `validation_status`，再核对版本详情中的可执行操作及阻止原因。完成核对后由管理员填写理由并确认。
4. 发布后核对现行考试总数、分班人数和教师场次。需要恢复时选择已归档的目标版本并执行回滚。切换到另一批次也会替换整份现行表。不会删除先前的日历或历史快照。

旧库只有完整、连续且无歧义的日期记录才能自动绑定批次。旧版本和旧实表保留原样，不能依据旧的成功标志自动接管。若发现历史发布记录没有可信的批次指针、现行安排与快照不一致或有无法解释的教师工作量，系统会阻止覆盖。此时请先在备份副本对账，不要清空表或手改指针。当前没有自动把旧实表转换成可发布版本的操作。

## 哪些版本可以发布

| 类型 | 生成方式 | 用途 |
| --- | --- | --- |
| `full` | 全部启用课程，包含同批次已锁定场次 | 复核后可发布 |
| `partial` | 只选部分课程或一类课程，且本批次没有现行版本 | 仅预览，不能替换整张考表 |
| `derived` | 从同批次现行版本局部重排 | 保留未选课程、锁定课程以及它们的考场与教师。复核整表通过后才可发布 |
| `adjust:…` | 管理员执行一次人工调整 | 原子生成并启用新版本，父版本归档 |
| `undo` | 撤销最近一次人工调整 | 复制调整前的完整安排，作为新版本生效 |

AB 两卷共同保留。锁定任一卷后，自动重排保留该门课的两卷。人工调整必须尊重锁定场次，包括同半天的巡考。对已归档版本执行显式回滚时，锁定状态也会恢复到目标版本。

## 接口和并发

- `GET /api/time-slots/periods` 返回批次。通过 `POST /api/time-slots/generate` 提交 `start_date` 和 `weeks`。不同批次必须日期不重叠，管理员另建时显式传 `new_period=true`。相同日历复用原时段。
- `POST /api/scheduler/run` 可指定 `period_id`。不指定时优先现行批次，没有生效版本时使用最早批次。省略 `course_ids` 或传空数组表示全选，再按 `strategy` 过滤。提交返回任务编号，按[后台任务接口](background-jobs.md)查询进度与 `data.result`。
- `GET /api/scheduler/versions` 返回全局修订号 `data.revision`、活动版本编号 `data.active_version_id` 与版本列表，可按 `period_id` 过滤。通过 `GET /api/scheduler/versions/{id}` 核对完整快照、父版本、理由、操作者、调整差异及最新可执行操作。查询指定版本的考试明细可用 `GET /api/exams/?version_id={id}`。
- 向 `POST /api/scheduler/apply/{id}` 或 `POST /api/scheduler/rollback/{id}` 提交**刚才核对的全局修订号**和 1–255 字的理由。不要使用批次编号、版本主键或草稿的 `base_revision` 替代当前修订号。

```json
{"expected_revision": 0, "reason": "期末安排已由各系复核"}
```

示例只适用于初始修订号为 0 的演练库。每次切换后修订号递增，包括回到曾经生效的版本。两个请求竞争同一修订号时至多一个生效。同一操作者以相同理由重试上一次已成功的相同切换请求时返回 `replayed=true`，工作量与审计不重复。收到 409 后应刷新并核对差异，不能自动替换修订号重试。

## 调整与撤销

`POST /api/adjustments/` 下的各操作都要提交 `expected_revision` 和 `reason`。考试编号取自核对过的现行版本，不跨版本复用页面上的旧编号。

| 操作 | 其他字段 |
| --- | --- |
| `set-lock` | `exam_id`、`is_locked` |
| `move-exam-time` | `exam_id`、`new_time_slot_id` |
| `change-classroom` | `exam_id`、`old_classroom_id`、`new_classroom_id` |
| `change-teacher` | `exam_id`、`old_teacher_id`、`new_teacher_id`、`role` |
| `redo-patrol` | `time_slot_id` |
| `teacher-swap` | `teacher_a_id`、`teacher_b_id`、`exam_a_id`、`exam_b_id` |
| `teacher-transfer` | `from_teacher_id`、`to_teacher_id`、`exam_id`，可指定 `role` |
| `teacher-batch-transfer` | `from_teacher_id`、`to_teacher_id`，可指定 `exam_ids`，省略表示全部岗位 |
| `undo-last` | 可指定要撤销的 `operation_id`，即调整产生的版本编号 |

教师调剂的 `/api/transfer` 兼容入口调用同一服务。巡考按半天交接，批量转交必须覆盖涉及的全部关联场次。任何一项冲突都会拒绝整次提交。只允许撤销最近一次仍在生效的人工调整。发生后续发布或回滚后，请通过历史版本核对恢复目标。

## 版本和数据如何对账

[输入读取](../app/services/schedule_inputs.py)固定当时的课程、班级人数、资源、时段和规则，班级成员只保留集合摘要。逐卷、考场、分班、监考、巡考和锁定信息保存在[版本快照](../app/services/version_snapshot.py)内。任务、请求编号、版本及调整历史均持久化到数据库。保存草稿和任务完成状态共用一个事务。

[版本服务](../app/services/versioning.py)先在写锁内比对当前版本与实表，再核查目标批次、实际资源和全部启用课程，重新执行[硬约束校验](scheduling-logic.md)。发布草稿要求其基础资料和规则仍然匹配。回滚与手调沿用目标版本当时的规则，仍要求资源和日历吻合。校验通过后，在同一事务中[重建现行明细并逐表复核](../app/services/current_schedule.py)，同时保存版本状态、指针和审计。固定岗按节计，巡考在同一实际日期的同一半天只计一次。

[版本往返测试](../tests/test_versioning.py)和[真实并发测试](../tests/test_postgres_guards.py)覆盖切换、过期请求、跨批次历史、写入中断和重复请求。[调整测试](../tests/test_adjustment.py)覆盖锁定、调时、换室、巡考及撤销。

[按版本导出](data-io.md)可以直接读取草稿、已发布或归档快照，无需先切换现行考表。导出失败时请核对版本编号和明细。版本回滚及报表均无法替代数据库备份。
