# 排考数据库初始化与旧库升级

在 `exam-scheduler` 根目录运行以下命令。使用专用 PostgreSQL 数据库，先在独立恢复副本验证。不要把真实连接信息放入仓库。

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
- 初始化脚本使用同一连接和事务，执行 `upgrade head` 并补齐周一至周五的 T1–T4 模板。可以顺序重复运行，请避免并行初始化。保留已生成的日期时段和现有模板的时间，不重排、不发布。模板重复或编码错误会停止。网页上的“重置时段”会删除已有时段，不能代替此脚本。
- `python -m alembic current` 核对版本，`python -m alembic check` 比对数据库与 ORM 的可检测差异。版本已登记的旧库可直接使用初始化脚本。仅运行 `python -m alembic upgrade head` 会创建或更新结构，不会填充模板。
- Docker 中可在上述命令前加 `docker compose exec api`。首次部署应在开放业务写入之前完成初始化。

版本图保留了现有迁移号。新增前置基线 `48a7f01ce0b2` 固化了首次迁移需要的 16 张表、7 个 PostgreSQL 枚举和相应外键与索引。已登记版本的库不会重新创建这些表。

```text
48a7f01ce0b2 → 1a529a0f1cbd → 971e7b161b7c ┬→ 6884e3d3c637 ┐
                                         └→ 9b84789eae36 ┴→ a3957421712f
```

## 无版本号的旧库

旧版 `create_all` 可能创建过业务表，却没有写入 `alembic_version`。直接运行初始化或创建基线会拒绝覆盖现有表。接管前应暂停写入，完成 PostgreSQL 全库备份，在独立副本恢复并演练下列步骤。应用内的 SQL 导出只含部分业务数据，不能用于完整还原。

1. 对副本运行 `python scripts/init_db.py --check`。脚本检查 Alembic 可比对的表、字段、索引、约束、主键和 PostgreSQL 枚举。它不验证所有触发器、服务器端默认值或业务数据。若出现未知差异，请保留旧库并核对建库历史、实际结构与数据，勿直接执行 `stamp head`。
2. 只在核对后选择与提示匹配的一条命令。脚本会再次检查结构和版本，再登记该版本并升级。

| 旧库结构 | 核对后的接管命令 |
| --- | --- |
| 已有日期和最大监考天数，仅缺 AB 卷专业偏好与容忍度 | `python scripts/init_db.py --adopt 6884e3d3c637` |
| 与当前完整结构匹配 | `python scripts/init_db.py --adopt a3957421712f` |

3. 执行 `python -m alembic current` 和 `python -m alembic check`。核对原有配置、教师场次、考试日期、考场分班、监考、巡考和历史版本快照。旧配置的新增 AB 卷偏好默认关闭，容忍度为 0.15。已有日期时段应保持不变，模板应恰好 20 条。通过后在停写窗口按相同流程升级目标库。
4. 若迁移失败，先检查 PostgreSQL 事务是否回滚。若升级后发现业务差异，应保持停写，恢复备份到独立库并核对后切换。**禁止使用 `downgrade base` 恢复业务数据**，该操作会删除基线表和枚举。

## 迁移回归

```sh
python -m pytest -q tests/test_database_config.py tests/test_migrations.py
```

默认使用 SQLite 内存库，并离线生成 PostgreSQL SQL。运行 PostgreSQL 实例测试时，请显式把 `SCHEDULER_TEST_POSTGRES_URL` 设置为独立测试库的同步连接，测试账号需要创建 schema 的权限。测试仅在随机 schema 中执行，事务结束后回滚，不读取应用的数据库地址作为测试目标。

用例覆盖空库建表、空测试结构降级与重建、保留已有配置的分支升级、两种无版本旧库的识别与接管、拒绝不完整结构、模板补齐与重复初始化。另有模拟已发布考表的回归用例，逐表核对原有日期、自定义时段、考生、班级、考试、考场、监考、巡考、版本快照和审计记录。新迁移应追加修订，若要扩展无版本旧库支持，请同时维护接管规则及对应回归样例。
