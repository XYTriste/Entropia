# 排考系统部署与日常操作

本手册面向使用 Docker Compose 的部署人员和教务人员。本机开发、备份演练与测试见[开发与运维手册](docs/操作手册.md)，旧库接管规则见[数据库迁移指南](docs/migrations.md)。

**如果已有排考数据，请先暂停写入、备份整个 PostgreSQL 业务库并验证恢复，再运行 `--check`。** 应用中的 SQL 导出只含部分排考记录，无法恢复完整数据库。

## 一、准备环境

使用 Docker 和 Docker Compose v2，以下命令在项目根目录执行。该目录应包含 `docker-compose.yml`、`scripts/init_db.py` 和 `.env.example`。上游为 [XYTriste/Entropia](https://github.com/XYTriste/Entropia)，主分支为 `master`。升级前请记录现有提交、工作区修改和数据库卷。

```powershell
git rev-parse --show-toplevel
git status --short --branch
git rev-parse HEAD
docker compose version
```

1. **仅首次配置**时复制模板。保留原有的 `.env`，不要把它提交到仓库。

   ```powershell
   if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
   ```

2. 在 `.env` 中设置 `POSTGRES_USER`、`POSTGRES_PASSWORD`、`POSTGRES_DB` 和独立的 `SCHEDULER_SECRET_KEY`。按[账号指南](docs/access-control.md)配置个人账号，未配置时仅开放健康检查、说明和静态外壳。已有数据库须使用实际凭据。修改模板里的密码不会修改已有数据库用户的密码。
3. 默认配置在宿主机使用 `SCHEDULER_DATABASE_HOST=127.0.0.1`、`SCHEDULER_DATABASE_PORT=5432`。Compose 在 API 容器内将主机和端口设为 `db:5432`，优先使用上述三个 `POSTGRES_*` 字段。旧连接 URL 的兼容方式见[开发与运维手册](docs/操作手册.md)。
4. 检查宿主机端口 80、8000、5432 是否空闲。冲突时只调整对应映射的宿主机端口，并更新访问地址。请限制网络访问，避免将数据库或管理接口直接暴露到公网。

## 二、首次部署与旧库升级

### 2.1 先确认数据来源

- **首次部署**时确认没有复用业务卷。当前 Compose 使用固定卷名 `exam-scheduler-postgres-data`。即使刚克隆代码，也可能连接已有数据库。
- **升级已有系统**时，先停业务写入。先核对在途任务，待完成或明确取消后，在原部署目录执行 `docker compose stop nginx api`。若已有 worker 服务，再执行 `docker compose stop worker`。确认没有其他写入程序。保留正在运行的数据库，完成[备份和独立恢复演练](docs/操作手册.md)后再更新代码、构建新镜像。先对恢复副本验证升级，再对原库重复已验证的步骤。
- 所有命令逐条执行。任何命令报错或目标库与预期不符时，停止后续步骤。不要删除数据卷、重置时段或手工改迁移版本。

### 2.2 只读检查目标库

以下命令用于 Compose 自带的 PostgreSQL。外部数据库或独立恢复副本可按[本机操作步骤](docs/操作手册.md)指定目标，避免误连 Compose 的 `db`。

```powershell
docker compose config --quiet
docker compose build api worker nginx
docker compose up -d --wait db
docker compose run --rm --no-deps api python scripts/init_db.py --check
```

检查结果决定下一步。`--check` 不写入数据。

| 检查结果 | 处理方式 |
| --- | --- |
| 确认是新空库 | 执行 2.3 的初始化命令 |
| 显示已有 Alembic 版本 | 核对修订号、备份和副本演练结果后执行 2.3 |
| 提示无版本旧库，结构匹配某修订 | 先按[无版本旧库接管说明](docs/migrations.md)核对结构，再给初始化命令加上提示的 `--adopt` 和对应修订号。完成后直接执行 2.3 的核验命令 |
| 未知结构、检查失败，或预期有数据却显示空库 | 暂停操作，核对连接、库名、卷、数据库结构与历史版本 |

### 2.3 初始化或升级并核验

API 启动时不会自动建表。对已经确认的空库或有迁移版本的库，执行一次初始化脚本。

```powershell
docker compose run --rm --no-deps api python scripts/init_db.py
```

脚本在同一事务内执行 Alembic 升级，并补齐周一至周五每天 T1–T4 共 20 条模板。原有模板时间和带日期的考试时段会保留。缺失模板时可在核对和备份后顺序重跑，避免并发初始化。

核验数据库版本和模型差异。

```powershell
docker compose run --rm --no-deps api python -m alembic current
docker compose run --rm --no-deps api python -m alembic check
```

确认版本到达迁移头且模型检查没有待处理差异。升级已有库还应核对课程、考场、班级人数、教师场次、时段日期和历史版本。若发现业务差异，请保持停写，在独立库恢复备份并核对后再切换。

### 2.4 启动与验收

```powershell
docker compose up -d api worker nginx
docker compose ps
Invoke-RestMethod -Uri 'http://localhost/api/health'
Start-Process 'http://localhost/api/time-slots/'
```

等待 API 就绪后再发送请求。健康检查应返回 `status=ok`。时段接口会提示输入个人账号和访问码，响应中过滤 `exam_date` 为空的模板应有 20 项。升级旧库时已有日期时段另计。另查 `docker compose logs --tail 100 worker`，确认[排考后台进程](docs/background-jobs.md)已启动。完成核验后再开放业务访问。

| 入口 | 默认地址 |
| --- | --- |
| Nginx 默认 React 首页 | [http://localhost/](http://localhost/) |
| 保留的旧版入口 | [原生 JS 页面](http://localhost/static/index.html) |
| Swagger API 文档 | [http://localhost/docs](http://localhost/docs) |
| 直接访问 FastAPI 文档 | [http://localhost:8000/docs](http://localhost:8000/docs) |

Compose 由 Nginx 提供 React 构建产物，更新前端代码后要重新构建并更新 nginx 容器。单独运行 Vite 开发服务见[开发与运维手册](docs/操作手册.md)。

## 三、日常启停与测试

普通停止和启动保留数据库卷。

```powershell
docker compose stop
docker compose start
docker compose ps
docker compose logs --tail 100 api worker
```

依赖或配置改变后按第二节重新构建、核验并启动。请勿用清理数据卷的命令排查启动故障。

在安装 Docker 和 Make 的环境执行 `make test`，可独立构建测试镜像并在断网容器中运行测试，无需启动业务库。`make test-cov` 输出覆盖率。没有 Make 时可按[本机或 Docker 测试步骤](docs/操作手册.md)执行。

## 四、基础数据维护

首次录入可按专业、班级、学生、教师、教室、课程、课程班级关联的顺序进行。学生和课程班级关联需要已有班级，课程班级关联还需要已有课程。

- “基础数据”按页签加载当前页，使用搜索可在该类全部记录中查找。React 新增课程时可搜索多个班级并跨页选择。删除前请核对已选总数。
- 批量导入时先下载模板、替换示例行并预检。全量模板需要七张非空表。核对有效行和警告后确认整批写入。若报告有错，先按工作表和单元格修订并重新预检。网络中断时先核对资料及审计再重试。见[导入说明](docs/data-io.md)。
- 批量删除前核实选中范围和关联的考试、教师与班级。保留必要备份。

## 五、排考流程

1. **核对输入**。确认课程关联班级和人数、公共课指定日期与时段、AB 卷设置、启用的教室容量和可用监考教师。
2. **检查考试日期**。在“自动排考”页选择考试周的第一个周一和 1–4 周的范围。首次生成时，每周产生 20 条带日期的时段。相同日历复用原时段，已有日期与请求不一致时会拒绝覆盖。补齐模板请按第二节操作。
3. **选择排考范围**。`full` 包含公共课和专业课，`public_only` 仅公共课，`major_only` 仅专业课。选择课程和监考参数后提交任务。刷新可恢复最近的任务进度。点击“取消排考”后核对返回状态。网络异常时先核对任务，必要时重试原请求。参见[状态与恢复流程](docs/background-jobs.md)。
4. **审阅草稿**。核对版本号、排考范围、漏排课程、冲突、教师负荷和考试日期。查看[独立校验报告](docs/scheduling-logic.md)，依据对象编号、实际值和要求值排查错误。旧版和内容已变化的草稿会显示未校验。
5. **核对并发布**。管理员可在核对完整草稿的批次、修订号、日期和确认范围后明确发布，填写操作理由。局部预览和未核实旧版本不能发布。切换、回滚和另建批次的步骤见[版本与撤销指南](docs/versioning.md)。

## 六、结果查看与导出

在“排考结果”页切换现行考表或目标版本，按总览、教师、教室、班级、课程核对安排。管理员和导出员可导出现行、草稿、已发布和归档考表。分发前确认版本编号及状态。草稿只供审核。

Excel 包括排考总览、教师监考、班级通知、考场签到、流动监考巡查和教师监考场次统计。统计表按实际日期分列，固定岗按节计，巡考同半天虽可覆盖多节但只计一次。

[按版本导出](docs/data-io.md)还支持单独的教师统计、JSON 和 SQL。SQL 只供预置匹配资料的隔离 PostgreSQL 空考表核对。**业务库备份请用完整数据库备份流程。**

## 七、手动微调

管理员可对托管现行版本调整时段、考场、监考或锁定状态。调整必须通过整表校验。撤销仅适用于最近一次仍在生效的人工调整。已有考试、巡考或已发布版本时，增改基础资料和导入也会被拒绝。详细限制见[权限表](docs/access-control.md)。

## 八、常见问题

| 现象 | 优先检查 |
| --- | --- |
| 健康检查正常，但业务页面空白 | 查看 API 日志和时段接口，按第二节核对数据库连接与迁移状态 |
| 时段模板不足 | 区分日期记录与模板，核对备份后用初始化脚本补齐。网页仅允许在准备考试日历前补模板 |
| 教室分配失败 | 核对同时段考试人数、启用教室的容量和分班限制 |
| 结果为空或报表只有表头 | 核对是否只有草稿、选中了哪个版本、当前正式考试记录是否存在，保留现场再排查 |
| 修改配置后仍连接旧库 | 检查进程环境中的主机或 URL 是否覆盖了 `.env` 配置，并核对 Compose 容器是否已按新配置重建 |
| 数据库端口 5432 被占用 | 保留已有数据库。若需另设宿主机端口，仅更改 Compose 的宿主机侧映射和本机连接端口，容器仍使用 `db:5432` |
| 更新后静态页面仍显示旧内容 | 在浏览器中强制刷新并核对静态文件路径，区分 Nginx 默认页与 Vite 开发页 |
| 审计日志缺失 | 部分操作未写入审计表。保留操作时间、版本号和服务日志，结合数据库备份核对实际改动 |
