# 考试排考系统

**开发入口**　[本机开发与测试](docs/操作手册.md) · [数据库升级](docs/migrations.md) · [部署与日常操作](OPERATIONS.md) · [第一阶段验收记录](docs/phase1-baseline.md)

**第四阶段已接入[批次、发布与回滚](docs/versioning.md)。** 先[配置账号](docs/access-control.md)。管理员可以发布经复核的新版本并进行调整。旧考表保持只读。已有数据请先备份，在隔离恢复副本上[验证迁移](docs/migrations.md)。

## 系统简介

考试排考系统是一个面向高校学院的智能排考管理平台，专为 **1000-2000人规模** 的学院考试场景设计。

- **适用场景**：中大型学院期末考试、补考、清考等各类考试排考
- **核心能力**：
  - 生成排考草稿，预览历史记录和现行考表
  - 个人账号分权及危险操作保护
  - 多维度可视化展示
- **技术特色**：
  - Google OR-Tools 约束规划求解器
  - PostgreSQL 关系型数据库
  - FastAPI 高性能异步框架
  - 轻量级前端（纯HTML/JS，无需构建）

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
- **导入**：支持Excel/CSV格式批量导入教师、教室、课程、班级、学生数据
- **导出**：支持Excel/JSON/SQL多种格式导出排考结果

### 8. 审计日志
记录写入和导出请求的个人账号，服务日志可核对访问结果。

### 10. 版本管理
排考结果自动版本化，支持保存多个排考方案，可随时切换对比不同版本。

## 系统架构

```
                    +------------------+
                    |     用户浏览器    |
                    +--------+---------+
                             |
                    +--------v---------+
                    |  Nginx (80端口)  |
                    |  - 反向代理       |
                    |  - 静态文件服务   |
                    |  - Gzip压缩      |
                    +--------+---------+
                             |
              +--------------+--------------+
              |                             |
    +---------v---------+       +-----------v---------+
    |  /api/* 反向代理   |       |  /static/ 静态文件  |
    |  -> api:8000      |       |  -> Nginx本地服务   |
    +---------+---------+       +--------------------+
              |
    +---------v---------+
    |  FastAPI 应用      |
    |  - API路由         |
    |  - 业务逻辑         |
    |  - OR-Tools排考    |
    +---------+---------+
              |
    +---------v---------+
    |  PostgreSQL 15     |
    |  - 基础数据         |
    |  - 排考结果         |
    |  - 审计日志         |
    +-------------------+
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
docker compose build api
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

打开浏览器访问：http://localhost

- 系统首页：http://localhost
- API文档：http://localhost/docs
- ReDoc文档：http://localhost/redoc

### 常用Docker命令

```bash
# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f api
docker compose logs -f db
docker compose logs -f nginx

# 重启服务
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

```bash
# 开发模式（热重载）
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 生产模式
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

服务启动后，访问 http://localhost:8000 即可。

## 项目目录结构

```
exam-scheduler/
├── app/                          # FastAPI应用主目录
│   ├── __init__.py
│   ├── main.py                   # FastAPI入口，注册路由和中间件
│   ├── config.py                 # 应用配置（环境变量读取）
│   ├── database.py               # 数据库连接（异步+同步引擎）
│   ├── models/                   # SQLAlchemy数据模型
│   │   ├── __init__.py
│   │   ├── major.py              # 专业模型
│   │   ├── class_group.py        # 班级模型
│   │   ├── teacher.py            # 教师模型
│   │   ├── student.py            # 学生模型
│   │   ├── classroom.py          # 教室模型
│   │   ├── course.py             # 课程模型
│   │   ├── time_slot.py          # 考试时段模型
│   │   ├── exam.py               # 考试安排模型
│   │   ├── audit_log.py          # 审计日志模型
│   │   └── schedule_version.py   # 排考版本模型
│   ├── schemas/                  # Pydantic数据验证模型
│   │   ├── __init__.py
│   │   ├── major.py
│   │   ├── class_group.py
│   │   ├── teacher.py
│   │   ├── student.py
│   │   ├── classroom.py
│   │   ├── course.py
│   │   ├── time_slot.py
│   │   ├── exam.py
│   │   └── audit_log.py
│   ├── crud/                     # 数据库CRUD操作
│   │   ├── __init__.py
│   │   ├── base.py               # 基础CRUD类
│   │   ├── major.py
│   │   ├── class_group.py
│   │   ├── teacher.py
│   │   ├── student.py
│   │   ├── classroom.py
│   │   ├── course.py
│   │   ├── exam.py
│   │   └── audit_log.py
│   ├── routers/                  # API路由
│   │   ├── __init__.py
│   │   ├── majors.py             # 专业管理API
│   │   ├── class_groups.py       # 班级管理API
│   │   ├── teachers.py           # 教师管理API
│   │   ├── students.py           # 学生管理API
│   │   ├── classrooms.py         # 教室管理API
│   │   ├── courses.py            # 课程管理API
│   │   ├── time_slots.py         # 时段管理API
│   │   ├── scheduler.py          # 排考引擎API
│   │   ├── exams.py              # 考试安排API
│   │   ├── audit_logs.py         # 审计日志API
│   │   └── health.py             # 健康检查API
│   ├── engine/                   # OR-Tools排考引擎
│   │   ├── __init__.py
│   │   ├── scheduler.py          # 排考求解器核心
│   │   ├── constraints.py        # 约束定义
│   │   ├── objective.py          # 优化目标
│   │   └── utils.py              # 引擎工具函数
│   ├── services/                 # 业务逻辑层
│   │   ├── __init__.py
│   │   ├── import_service.py     # 数据导入服务
│   │   ├── export_service.py     # 数据导出服务
│   │   └── teacher_transfer.py   # 教师调剂服务
│   ├── utils/                    # 工具函数
│   │   ├── __init__.py
│   │   ├── excel_parser.py       # Excel解析工具
│   │   ├── csv_parser.py         # CSV解析工具
│   │   └── validators.py         # 数据验证工具
│   └── static/                   # 前端静态文件
│       ├── index.html            # 主页入口
│       ├── css/
│       │   └── style.css         # 自定义样式
│       └── js/
│           └── app.js            # 前端应用逻辑
├── tests/                        # 测试目录
│   ├── __init__.py
│   ├── conftest.py               # Pytest配置和夹具
│   ├── test_scheduler.py         # 排考引擎测试
│   ├── test_api.py               # API接口测试
│   └── test_import.py            # 数据导入测试
├── migrations/                   # Alembic数据库迁移
│   ├── versions/                 # 迁移脚本
│   └── env.py                    # 迁移环境配置
├── scripts/                      # 辅助脚本
│   ├── init_db.py                # 数据库初始化
│   └── generate_test_data.py     # 测试数据生成
├── requirements.txt              # Python依赖清单
├── alembic.ini                   # Alembic配置文件
├── Dockerfile                    # Docker多阶段构建
├── docker-compose.yml            # Docker编排
├── nginx.conf                    # Nginx反向代理配置
├── .dockerignore                 # Docker构建忽略
├── .env.example                  # 环境变量模板
├── Makefile                      # 常用命令快捷方式
└── README.md                     # 项目说明文档
```

## API文档

系统启动后，可通过以下地址访问自动生成的API文档：

- **Swagger UI**（交互式API测试）：http://localhost/docs
- **ReDoc**（美观的API文档）：http://localhost/redoc
- **OpenAPI JSON**：http://localhost/openapi.json

### 主要API端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/majors` | CRUD | 专业管理 |
| `/api/class-groups` | CRUD | 班级管理 |
| `/api/teachers` | CRUD | 教师管理 |
| `/api/students` | CRUD | 学生管理 |
| `/api/classrooms` | CRUD | 教室管理 |
| `/api/courses` | CRUD | 课程管理 |
| `/api/time-slots` | CRUD | 时段管理 |
| `/api/scheduler/run` | POST | 执行自动排考 |
| `/api/scheduler/status` | GET | 查询排考状态 |
| `/api/exams` | CRUD | 考试安排管理 |
| `/api/exams/export` | GET | 导出排考结果 |
| `/api/audit-logs` | GET | 审计日志查询 |

## 测试

在仓库根目录使用 Python 3.11 或 3.12 的独立虚拟环境。默认测试使用 SQLite 内存库，无需 `.env`。额外的 PostgreSQL 迁移回归必须显式指定独立测试库，见[迁移指南](docs/migrations.md)。

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest --collect-only -q
python -m pytest -q
python -m pytest -q tests/test_scheduler_constraints.py tests/test_result_validation.py tests/test_staffing.py
```

最后一条单独验收排考生成和独立校验。全量套件中，标记为 `XFAIL` 的用例仍会执行，仅接受指定的失败。修复后意外通过也会使检查失败，此时应核实修复并移除对应标记。请分别观察排考约束、手动调整、版本恢复、导入和导出用例。

如需通过 Docker 测试，运行 `make test` 或执行下列等价命令。测试镜像与 API 运行镜像分离，运行时不挂载配置也不联网。

```bash
docker build --target test -t entropia-tests:local .
docker run --rm --network none entropia-tests:local
```

前端在 `app_react` 目录运行 `npm ci --ignore-scripts` 和 `npm run build`。独立运行 `npm run typecheck` 可检查已知的类型问题。构建通过不代表类型检查通过。

[持续集成](.github/workflows/ci.yml)在 Python 3.11 和 3.12 上跑全量套件与 PostgreSQL 15 迁移测试，并使用 Node.js 24 构建 React 前端。升级依赖时编辑 `requirements.in` 和 `requirements-dev.in`，按下面的顺序重新生成两个锁文件并复测。

```bash
uv pip compile --universal --python-version 3.11 --no-annotate --no-emit-index-url requirements.in -o requirements.txt
uv pip compile --universal --python-version 3.11 --no-annotate --no-emit-index-url requirements-dev.in -c requirements.txt -o requirements-dev.txt
```

## 数据导入格式

### CSV模板说明

系统支持CSV格式批量导入基础数据。以下是各表的字段说明：

#### 教师表（teachers.csv）

| 字段 | 说明 | 类型 | 必填 | 示例 |
|------|------|------|------|------|
| name | 姓名 | 字符串 | 是 | 张三 |
| teacher_type | 教师类型 | 枚举 | 是 | full_time/part_time |
| max_slots | 最大监考场次 | 整数 | 是 | 6 |
| phone | 联系电话 | 字符串 | 否 | 13800138000 |

#### 教室表（classrooms.csv）

| 字段 | 说明 | 类型 | 必填 | 示例 |
|------|------|------|------|------|
| name | 教室名称 | 字符串 | 是 | A101 |
| capacity | 容量 | 整数 | 是 | 50 |
| room_type | 类型 | 枚举 | 是 | regular/tiered |
| building | 所属教学楼 | 字符串 | 否 | A教学楼 |
| floor | 楼层 | 整数 | 否 | 1 |

#### 课程表（courses.csv）

| 字段 | 说明 | 类型 | 必填 | 示例 |
|------|------|------|------|------|
| name | 课程名称 | 字符串 | 是 | 数据结构 |
| code | 课程代码 | 字符串 | 是 | CS201 |
| course_type | 课程类型 | 枚举 | 是 | public/major |
| credits | 学分 | 整数 | 是 | 3 |
| has_ab_paper | 是否有AB卷 | 布尔 | 否 | true |

#### 班级表（class_groups.csv）

| 字段 | 说明 | 类型 | 必填 | 示例 |
|------|------|------|------|------|
| name | 班级名称 | 字符串 | 是 | 计算机科学大一1班 |
| code | 班级代码 | 字符串 | 是 | CLS0001 |
| major_id | 所属专业ID | 整数 | 是 | 1 |
| grade_year | 年级 | 整数 | 是 | 1 |
| student_count | 学生人数 | 整数 | 是 | 30 |

#### 学生表（students.csv）

| 字段 | 说明 | 类型 | 必填 | 示例 |
|------|------|------|------|------|
| name | 姓名 | 字符串 | 是 | 学生001 |
| student_code | 学号 | 字符串 | 是 | STU000001 |
| class_id | 所属班级ID | 整数 | 是 | 1 |

### Excel导入

系统同时支持Excel(.xlsx)格式导入，要求：
- 每个Sheet对应一个数据表
- 第一行为表头（字段名）
- 数据从第二行开始
- 支持多个Sheet同时导入

## 排考流程

1. 在独立演练库录入基础资料并确认课程、班级关系。核对考生人数、教室和教师上限。
2. 确认 20 个模板及考试周，生成带日期的时段。相同请求会复用原记录，拒绝破坏性的重新生成。
3. 配置公共课指定时段、AB 卷和监考规则，选择课程范围后生成草稿。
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
