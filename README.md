# 考试排考系统

**开发入口**　[本机开发与测试](docs/操作手册.md) · [数据库升级](docs/migrations.md) · [部署与日常操作](OPERATIONS.md) · [第一阶段验收记录](docs/phase1-baseline.md)

使用现有数据库时先按[迁移指南](docs/migrations.md)升级到 `3c93963b39ea`。请同时启动 API 和[排考后台进程](docs/background-jobs.md)。

先[配置账号](docs/access-control.md)，再[预检并导入资料](docs/data-io.md)。管理员可[复核、发布与回滚](docs/versioning.md)。旧考表保持只读。已有数据请先备份，在隔离恢复副本上[验证迁移](docs/migrations.md)。

## 系统简介

考试排考系统是一个面向高校学院的智能排考管理平台，专为 **1000-2000人规模** 的学院考试场景设计。

- **适用场景**：中大型学院期末考试、补考、清考等各类考试排考
- **核心能力**：
  - 后台生成排考草稿，支持取消、刷新恢复、超时处理和重复提交保护
  - 基础资料按页加载与查询，支持查看历史记录和现行考表
  - 个人账号分权及危险操作保护
  - 多维度可视化展示
- **技术特色**：
  - Google OR-Tools 约束规划求解器
  - PostgreSQL 关系型数据库
  - FastAPI 高性能异步框架
  - React 前端和保留的原生 JS 页面

## 功能特性

### 1. 自动排考引擎
先按日期和节次试排课程与考场，再由 OR-Tools CP-SAT 联合分配固定监考和巡考。独立校验器逐项核对最终明细。详见[排考逻辑和校验范围](docs/scheduling-logic.md)。

### 2. AB卷自动分配
以班级为单位分卷，尽量平衡两组人数。可配置同专业集中偏好。

### 3. 教室资源优化
优先安排整班，必要时尝试将班级近似均分至两或三间教室。

### 4. 教师负荷均衡
支持设置每位教师的最大监考场次，系统通过软约束优化教师负荷分布，避免个别教师负担过重。

### 5. 多维度可视化
- **总览视图**：全部考试的时间轴展示
- **教师视图**：每位教师的监考安排一览
- **教室视图**：每间教室的使用情况
- **班级视图**：每个班级的考试时间表
- **课程视图**：每门课程的考试分布

### 6. 保护现行考表
管理员切换版本必须提供当前修订号和操作理由。微调和调剂须通过整表校验，撤销会生成新版本。已发布或归档版本不可删除。

### 7. 数据导入导出
- Excel 与 CSV 共用预检和整批提交逻辑。表内错误可定位到工作表、行和列。
- 现行考表、草稿、已发布和归档版本可导出 Excel、教师统计、JSON 或 SQL。

### 8. 审计日志
记录写入和导出请求的个人账号，服务日志可核对访问结果。

### 9. 后台任务
提交时返回任务编号。后台读取同一批次的资料，用独立子进程完成排考。进度、超时、失败和取消状态保存在数据库中，支持刷新恢复。详见[任务状态与故障处理](docs/background-jobs.md)。

### 10. 版本管理
排考结果自动版本化，支持保存多个排考方案，可随时切换对比不同版本。

## 系统架构

```mermaid
flowchart LR
    Browser[浏览器] --> Nginx[Nginx]
    Nginx --> Web[React 与旧版静态页]
    Nginx --> API[FastAPI]
    API <--> DB[(PostgreSQL)]
    Worker[排考后台进程] <-->|领取任务与保存草稿| DB
    Worker <-->|输入与进度、结果| Solver[独立求解子进程]
```

## 技术栈

| 层级 | 技术 | 版本 |
|------|------|------|
| 后端语言 | Python | 3.11+ |
| Web框架 | FastAPI | 0.100+ |
| ORM | SQLAlchemy | 2.0+ |
| 数据库 | PostgreSQL | 15+ |
| 异步驱动 | asyncpg | 0.28+ |
| 求解器 | Google OR-Tools | 9.7+ |
| 迁移工具 | Alembic | 1.12+ |
| Web服务器 | Nginx | Alpine |
| 容器化 | Docker + docker compose | - |
| 前端 | React + Vite（app_react），原生 JS（app/static） | 两个入口 |

## 快速开始（Docker方式）

需要 Docker 和 Compose v2。以下流程适用于新空库。已有数据库先按[迁移指南](docs/migrations.md)核对版本。

### 1. 克隆项目

```bash
git clone https://github.com/XYTriste/Entropia.git exam-scheduler
cd exam-scheduler
```

### 2. 首次配置

```bash
test -f .env || cp .env.example .env
```

编辑 `.env`，填写 `POSTGRES_PASSWORD` 和独立密钥，按[账号指南](docs/access-control.md)设置 `SCHEDULER_ACCOUNTS`。已有配置请保留。API 容器内使用数据库服务名 `db`，宿主机可设置 `127.0.0.1`。

### 3. 构建后检查空库

```bash
docker compose config --quiet
docker compose build api worker nginx
docker compose up -d db
docker compose run --rm api python scripts/init_db.py --check
```

### 4. 建表、补齐 20 条时段模板并启动服务

确认是目标空库后执行。若提示无版本号旧库，先查看[接管流程](docs/migrations.md)。

```bash
docker compose run --rm api python scripts/init_db.py
docker compose up -d
```

### 5. 生成测试数据（仅限独立演示库）

```bash
docker compose exec api python scripts/generate_test_data.py
```

此步骤将生成：
- 5个专业、40个班级、1000名学生
- 50名教师、15个教室、12门课程

### 6. 访问系统

- [React 首页](http://localhost/)
- [旧版静态页面](http://localhost/static/index.html)
- API文档：http://localhost/docs
- ReDoc文档：http://localhost/redoc

### 常用Docker命令

```bash
# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f api worker
docker compose logs -f db
docker compose logs -f nginx

# 单独重启 API，已领取的任务由 worker 继续处理
docker compose restart api

# 停止所有服务
docker compose down

# 重新构建镜像
docker compose build --no-cache
```

## 手动安装（非Docker方式）

### 环境要求

- Python 3.11+
- PostgreSQL 15+
- pip 包管理器
- git

### 安装步骤

#### 1. 创建Python虚拟环境

```bash
python3.11 -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows
```

#### 2. 安装Python依赖

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
```

#### 3. 创建并配置专用 PostgreSQL 数据库

由数据库管理员创建空库及有迁移权限的账号。仅首次安装时从 `.env.example` 复制 `.env`，填写数据库连接信息，按[账号指南](docs/access-control.md)配置访问码。[本机操作步骤](docs/操作手册.md)包含 PowerShell 示例。

#### 4. 检查后初始化

```bash
python scripts/init_db.py --check
# 确认是目标空库或已演练升级的已登记库后再运行
python scripts/init_db.py
python -m alembic check
```

#### 5. 启动服务

在项目根目录选择一种方式启动 API。

```bash
# 开发模式（热重载）
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 生产模式
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

另开一个终端，启用同一虚拟环境和数据库配置，启动持续运行的后台进程。

```bash
python -m scripts.schedule_worker
```

服务启动后，可访问[旧版静态页面](http://localhost:8000/static/index.html)。React 本机启动方式见[操作手册](docs/操作手册.md)。

## 主要代码入口

| 模块 | 文件 |
| --- | --- |
| API 与权限 | [应用入口](app/main.py)、[权限与审计](app/access.py)、[排考接口](app/routers/scheduler.py) |
| 后台排考 | [启动命令](scripts/schedule_worker.py)、[任务队列](app/services/schedule_queue.py)、[后台处理](app/services/schedule_worker.py)、[子进程](app/engine/solver_process.py) |
| 引擎与复核 | [主引擎](app/engine/scheduler.py)、[课程试排](app/engine/placement.py)、[监考分配](app/engine/staffing.py)、[独立校验](app/engine/validation.py) |
| 版本 | [输入读取](app/services/schedule_inputs.py)、[快照](app/services/version_snapshot.py)、[发布、回滚与调整](app/services/versioning.py) |
| 基础资料与报表 | [列表分页](app/crud/pagination.py)、[整批导入](app/services/import_pipeline.py)、[结果查询](app/services/result_data.py)、[导出数据](app/services/export_data.py) |
| 前端 | [React](app_react/src/App.tsx)、[旧版](app/static/js/app.js)、[生成接口类型](app_react/scripts/generate-api.mjs) |
| 部署 | [数据库初始化](scripts/init_db.py)、[迁移说明](docs/migrations.md)、[Compose](docker-compose.yml)、[Nginx](nginx.conf) |

## API文档

系统启动后，可通过以下地址访问自动生成的API文档：

- **Swagger UI**（交互式API测试）：http://localhost/docs
- **ReDoc**（美观的API文档）：http://localhost/redoc
- **OpenAPI JSON**：http://localhost/openapi.json

### 主要API端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/majors/` | CRUD | 专业管理 |
| `/api/classes/` | CRUD | 班级管理 |
| `/api/teachers/` | CRUD | 教师管理 |
| `/api/students/` | CRUD | 学生管理 |
| `/api/classrooms/` | CRUD | 教室管理 |
| `/api/courses/` | CRUD | 课程管理 |
| `/api/time-slots/` | CRUD | 时段管理 |
| `/api/scheduler/run` | POST | 提交排考任务，HTTP 202 返回任务编号 |
| `/api/scheduler/latest` | GET | 恢复本账号最近排考任务 |
| `/api/scheduler/cancel/{job_id}` | POST | 取消排队或运行中的任务 |
| `/api/scheduler/status/{job_id}` | GET | 查询排考状态 |
| `/api/exams/` | GET | 按版本查看考试明细 |
| `/api/import-export/import-excel-all` | POST | 七表预检与导入 |
| `/api/import-export/export/{format}` | GET | 按版本导出排考结果 |
| `/api/audit-logs/` | GET | 审计日志查询 |

## 测试

在仓库根目录使用 Python 3.11 或 3.12 的独立虚拟环境。默认测试使用 SQLite 内存库，无需 `.env`。额外的 PostgreSQL 迁移回归必须显式指定独立测试库，见[迁移指南](docs/migrations.md)。

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest --collect-only -q
python -m pytest -q
python -m pytest -q tests/test_scheduler_constraints.py tests/test_result_validation.py tests/test_staffing.py
```

最后一条单独验收排考生成和独立校验。另有[双前端浏览器测试](docs/操作手册.md)，需提供独立的 React 构建和 Chromium 浏览器。

如需通过 Docker 测试，运行 `make test` 或执行下列等价命令。测试镜像与 API 运行镜像分离，运行时不挂载配置也不联网。

```bash
docker build --target test -t entropia-tests:local .
docker run --rm --network none entropia-tests:local
```

前端在 `app_react` 目录运行 `npm ci --ignore-scripts`，依次执行 `npm run api:check`、`npm run typecheck`、`node --test src/*.test.mjs` 和 `npm run build`。修改接口后按[前端说明](app_react/README.md)更新生成类型。

[持续集成](.github/workflows/ci.yml)在 Python 3.11 和 3.12 上跑全量套件与 PostgreSQL 15 迁移测试，并使用 Node.js 24 检查和构建 React 前端，验收双前端业务流程与 Nginx 路由。升级依赖时编辑 `requirements.in` 和 `requirements-dev.in`，按下面的顺序重新生成两个锁文件并复测。

```bash
uv pip compile --universal --python-version 3.11 --no-annotate --no-emit-index-url requirements.in -o requirements.txt
uv pip compile --universal --python-version 3.11 --no-annotate --no-emit-index-url requirements-dev.in -c requirements.txt -o requirements-dev.txt
```

## 数据导入与导出

在“导入导出”页下载 Excel 模板，替换示例行后预检。全量导入要求七张业务表都有数据，只补一类资料时使用单表。确认提交时再次校验，任一表有错误则整批不写入。接口调用记得先加 `?dry_run=true`。

导出时核对所选版本和状态。两周相同节次按实际日期分别统计。参见[填写要求、报错定位、按版本导出与命令行示例](docs/data-io.md)。

## 排考流程

1. 在独立演练库录入基础资料并确认课程、班级关系。核对考生人数、教室和教师上限。
2. 确认 20 个模板及考试周，生成带日期的时段。相同请求会复用原记录，拒绝破坏性的重新生成。
3. 配置公共课指定时段、AB 卷和监考规则，选择课程范围后提交[后台排考任务](docs/background-jobs.md)。查看进度和结果，刷新后可恢复。
4. 核对版本号、逐班时段、教室、监考、巡考及多周工作量。查看校验状态和错误明细。局部预览不能发布。从现行版本派生的完整草稿会保留未选及锁定场次，管理员复核后才能发布。

## 硬约束与软偏好

硬约束涵盖课程完整性、每班人数守恒、班级和已知学生互斥、公共课指定时段、AB 卷同日连排、考场容量与占用、逐室监考、半天巡考、教师场次和启用的出勤天数上限。教师类型偏好、同类教师工作量均衡与集中出勤在满足硬约束后优化。详见[实际规则与案例](docs/scheduling-logic.md)。

## 常见问题

### Q: 排考失败怎么办？

**A:** 排考失败通常由以下原因导致：

1. **资源不足**：教室容量总和小于考试人数需求
   - 解决：增加可用教室或减少单场次人数

2. **时间冲突**：硬约束冲突无法避免
   - 解决：增加考试时段，或拆分大班级

3. **求解超时**：问题规模过大
   - 解决：先记录规模、参数和耗时，复核引擎的求解时间设置

4. **教师不足**：可用教师总数不够
   - 解决：增加兼职教师或放宽教师上限

按校验报告中的规则编号、对象、实际值和要求值核对。选时段和分配考场采用贪心算法，试排失败仍可能存在其他可行的排法。

### Q: 如何调整已排考的考试？

新系统管理的现行考表支持调时、换室、换人、锁定、重排巡考和批量调剂。参见[版本与撤销指南](docs/versioning.md)。已有旧实表仍需单独核对。

### Q: 如何备份排考数据？

暂停写入并进行 PostgreSQL 全库备份，再用独立空库验证可恢复性。参见[备份与恢复](docs/操作手册.md)。页面上的版本、SQL 和 Excel 导出都无法用于完整恢复。

### Q: Docker启动后数据库连接失败？

**A:** 排查步骤：

1. 检查数据库容器是否健康：`docker compose ps`
2. 查看数据库日志：`docker compose logs db`
3. 确认环境变量中的数据库地址正确
4. 在Docker环境中应使用 `db` 作为主机名，而非 `localhost`

### Q: 如何升级系统？

核对本地分支和修改，先备份数据库并验证恢复。仅在干净的本地 `master` 分支使用 `git pull --ff-only origin master`。按[部署手册](OPERATIONS.md)重建镜像，在独立数据库副本完成[迁移演练](docs/migrations.md)后再安排停写升级。

## 版本历史

| 版本 | 日期 | 更新内容 |
|------|------|----------|
| v1.0.0 | 2024-01 | 初始版本，核心排考功能 |
| v1.1.0 | 2024-02 | 新增教师调剂功能 |
| v1.2.0 | 2024-03 | 新增多维度可视化 |
| v1.3.0 | 2024-04 | 新增审计日志和版本管理 |

## License

本项目基于 MIT License 开源协议发布。

Copyright (c) 2024 Exam Scheduler Team

## 致谢

- [FastAPI](https://fastapi.tiangolo.com/) - 高性能Web框架
- [SQLAlchemy](https://www.sqlalchemy.org/) - Python SQL工具包
- [Google OR-Tools](https://developers.google.com/optimization) - 约束规划求解器
- [PostgreSQL](https://www.postgresql.org/) - 开源关系型数据库
- [Tailwind CSS](https://tailwindcss.com/) - 实用优先CSS框架
