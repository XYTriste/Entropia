"""迁移回归。默认只用 SQLite 内存库，可显式指定独立的 PostgreSQL 测试库。"""

import json
import os
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.models import Base, ExamPeriod, ScheduleConfig, ScheduleTask, ScheduleVersion, TimeSlot
from scripts.init_db import (
    AB_REVISION,
    DATE_REVISION,
    PERIOD_REVISION,
    TASK_REVISION,
    initialize,
    migration_config,
)


@pytest.fixture
def migration_db():
    """新建连接和独立事务，不读取项目的生产连接。PostgreSQL 只使用随机测试 schema。"""
    pg = os.environ.get("SCHEDULER_TEST_POSTGRES_URL")
    engine = sa.create_engine(pg or "sqlite://", poolclass=sa.pool.NullPool)
    with engine.connect() as conn:
        with conn.begin() as transaction:
            if pg:
                assert conn.dialect.name == "postgresql"
                schema = f"test_migrations_{uuid4().hex}"
                conn.execute(sa.schema.CreateSchema(schema))
                conn.exec_driver_sql(f'SET LOCAL search_path TO "{schema}"')
                assert conn.scalar(sa.text("SELECT current_schema()")) == schema
            else:
                conn.exec_driver_sql("PRAGMA foreign_keys=ON")
            yield conn
            transaction.rollback()


def test_postgres_sql_creates_business_tables_before_alter(migration_db):
    config = migration_config(migration_db)
    config.attributes["url"] = "postgresql://"
    config.output_buffer = output = StringIO()
    command.upgrade(config, "head", sql=True)
    sql = output.getvalue()
    for table in Base.metadata.tables:
        assert sql.count(f"CREATE TABLE {table} (") == 1
    for table in ("schedule_configs", "time_slots"):
        assert sql.index(f"CREATE TABLE {table} (") < sql.index(f"ALTER TABLE {table} ")
    assert sql.count("CREATE TYPE ") == 7
    assert not sa.inspect(migration_db).get_table_names()


def test_upgrade_from_empty_database_and_rebuild(migration_db):
    db = migration_db
    assert "空库" in initialize(db, check=True)
    assert not sa.inspect(db).get_table_names()
    config = migration_config(db)
    command.upgrade(config, "head")
    assert MigrationContext.configure(db).get_current_heads() == (TASK_REVISION,)
    assert compare_metadata(MigrationContext.configure(db), Base.metadata) == []
    # 限此事务内刚创建的空测试结构，检查 PostgreSQL 特有的枚举可重新创建。
    command.downgrade(config, "base")
    assert set(sa.inspect(db).get_table_names()) == {"alembic_version"}
    command.upgrade(config, "head")
    assert compare_metadata(MigrationContext.configure(db), Base.metadata) == []


@pytest.mark.parametrize("has_revision", [True, False])
def test_upgrade_preserves_old_config_and_dated_slots(migration_db, has_revision):
    db = migration_db
    config = migration_config(db)
    command.upgrade(config, DATE_REVISION)
    db.execute(
        sa.text(
            "INSERT INTO schedule_configs "
            "(fixed_teachers_per_room, patrol_teacher_count_per_slot_pair, max_days, "
            "exam_weeks, created_at, updated_at) VALUES (1, 3, 5, 2, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
    )
    db.execute(
        sa.insert(TimeSlot).values(
            day_of_week=1,
            slot_code="T1",
            start_time="09:00",
            end_time="10:30",
            is_continuous=True,
            exam_date=date(2026, 6, 1),
        )
    )
    if not has_revision:
        # 模拟曾由 create_all 建表、没有版本号的库。
        db.exec_driver_sql("DROP TABLE alembic_version")
        assert DATE_REVISION in initialize(db, check=True)
        with pytest.raises(RuntimeError, match="无版本旧库"):
            initialize(db, adopt=AB_REVISION)
        assert "alembic_version" not in sa.inspect(db).get_table_names()

    initialize(db, adopt=None if has_revision else DATE_REVISION)
    initialize(db)
    assert MigrationContext.configure(db).get_current_heads() == (TASK_REVISION,)
    row = db.execute(sa.select(ScheduleConfig.__table__)).mappings().one()
    assert (row["max_days"], row["exam_weeks"], row["patrol_teacher_count_per_slot_pair"]) == (
        5,
        2,
        3,
    )
    assert row["ab_major_preference"] is False
    assert row["ab_major_tolerance"] == pytest.approx(0.15)
    slots = db.execute(sa.select(TimeSlot.__table__)).mappings().all()
    templates = [s for s in slots if s["exam_date"] is None]
    assert len(templates) == 20
    assert {(s["day_of_week"], s["slot_code"]) for s in templates} == {
        (day, f"T{i}") for day in range(1, 6) for i in range(1, 5)
    }
    assert [(s["exam_date"], s["start_time"]) for s in slots if s["exam_date"]] == [
        (date(2026, 6, 1), "09:00")
    ]
    assert all(s["period_id"] is None for s in slots)
    assert db.scalar(sa.select(ExamPeriod.id)) is None


def seed_published_schedule(db):
    """给升级前的库填入一场模拟考试，使用数据库实际生成的外键和版本快照。"""

    def add(table, **values):
        result = db.execute(Base.metadata.tables[table].insert().values(**values))
        return result.inserted_primary_key[0]

    major = add("majors", name="示例专业")
    group = add("classes", name="示例班", major_id=major, grade=1)
    add("students", name="模拟考生", student_no="DEMO-1", class_id=group)
    course = add("courses", name="示例课程")
    add("course_classes", course_id=course, class_id=group, grade=1)
    slot = add(
        "time_slots",
        day_of_week=1,
        slot_code="T1",
        start_time="09:00",
        end_time="10:30",
        exam_date=date(2026, 6, 1),
    )
    add("time_slots", day_of_week=1, slot_code="T1", start_time="09:15", end_time="10:45")
    exam = add("exams", course_id=course, time_slot_id=slot, exam_label="A", status="SCHEDULED")
    room = add("classrooms", name="模拟考场", capacity=40)
    assignment = add("exam_classrooms", exam_id=exam, classroom_id=room, total_students=1)
    add("exam_classroom_classes", exam_classroom_id=assignment, class_id=group)
    for name in ("监考甲", "监考乙"):
        teacher = add("teachers", name=name, current_slots=1)
        add("exam_teachers", exam_id=exam, teacher_id=teacher, classroom_id=room, role="FIXED")
    patrol = add("teachers", name="巡考丙", current_slots=1)
    add("patrol_teachers", time_slot_id=slot, teacher_id=patrol)
    now = datetime.now(timezone.utc)
    version = add(
        "schedule_versions",
        version_no="demo-001",
        created_at=now,
        status="PUBLISHED",
        data_snapshot=json.dumps({"exams": [{"id": exam, "time_slot_id": slot}]}),
    )
    add("audit_logs", action="publish", entity_type="version", entity_id=version, created_at=now)


def published_rows(db):
    """比对升级前后考务数据，排除会新增字段的配置和新补的空白时段。"""
    result = {}
    for table in Base.metadata.sorted_tables:
        if table.name in ("schedule_configs", "exam_periods", "schedule_tasks", "schedule_task_requests"):
            continue
        if table.name == "schedule_versions":
            columns = [
                table.c[name]
                for name in (
                    "id",
                    "created_at",
                    "updated_at",
                    "version_no",
                    "status",
                    "description",
                    "data_snapshot",
                )
            ]
        else:
            columns = [c for c in table.c if c.name != "period_id"]
        query = sa.select(*columns).order_by(table.c.id)
        if table.name == "time_slots":
            query = query.where(
                sa.or_(table.c.exam_date.is_not(None), table.c.start_time == "09:15")
            )
        result[table.name] = db.execute(query).all()
    return result


def test_upgrade_preserves_published_schedule_and_custom_template(migration_db):
    db = migration_db
    command.upgrade(migration_config(db), DATE_REVISION)
    seed_published_schedule(db)
    before = published_rows(db)
    assert all(before.values())
    initialize(db)
    initialize(db)
    assert published_rows(db) == before
    assert db.scalar(sa.select(sa.func.count()).select_from(TimeSlot)) == 21


def test_adopt_current_create_all_only_after_explicit_match(migration_db):
    db = migration_db
    Base.metadata.create_all(db)
    assert TASK_REVISION in initialize(db, check=True)
    with pytest.raises(RuntimeError, match="无版本旧库"):
        initialize(db)
    with pytest.raises(RuntimeError, match="无版本旧库"):
        initialize(db, adopt=PERIOD_REVISION)
    assert "alembic_version" not in sa.inspect(db).get_table_names()
    initialize(db, adopt=TASK_REVISION)
    assert MigrationContext.configure(db).get_current_heads() == (TASK_REVISION,)
    with pytest.raises(RuntimeError, match="重复接管"):
        initialize(db, adopt=AB_REVISION)


def calendar_rows(weeks=2):
    hours = [("09:00", "10:30"), ("10:40", "12:10"), ("14:00", "15:30"), ("15:40", "17:10")]
    return [
        dict(
            exam_date=date(2026, 6, 1) + timedelta(weeks=week, days=day),
            day_of_week=day + 1,
            slot_code=f"T{n}",
            start_time=start,
            end_time=end,
            is_continuous=n in (1, 3),
        )
        for week in range(weeks)
        for day in range(5)
        for n, (start, end) in enumerate(hours, 1)
    ]


@pytest.mark.parametrize("has_revision", [True, False])
def test_bind_complete_calendar_without_trusting_old_published_version(migration_db, has_revision):
    db = migration_db
    command.upgrade(migration_config(db), AB_REVISION)
    seed_published_schedule(db)
    db.execute(sa.insert(TimeSlot), calendar_rows()[1:])  # 首日 T1 已被旧考试引用。
    before = published_rows(db)
    if not has_revision:
        db.exec_driver_sql("DROP TABLE alembic_version")
        assert AB_REVISION in initialize(db, check=True)
        assert "exam_periods" not in sa.inspect(db).get_table_names()
        with pytest.raises(RuntimeError, match="无版本旧库"):
            initialize(db, adopt=PERIOD_REVISION)
    initialize(db, adopt=None if has_revision else AB_REVISION)
    initialize(db)
    assert published_rows(db) == before
    assert compare_metadata(MigrationContext.configure(db), Base.metadata) == []
    period = db.execute(sa.select(ExamPeriod.__table__)).mappings().one()
    assert (period.start_date, period.weeks, period.active_version_id, period.revision) == (
        date(2026, 6, 1),
        2,
        None,
        0,
    )
    slots = db.execute(sa.select(TimeSlot.exam_date, TimeSlot.period_id)).all()
    assert len(slots) == 60
    assert all(pid == (period.id if day else None) for day, pid in slots)
    version = db.execute(sa.select(ScheduleVersion.__table__)).mappings().one()
    assert all(
        version[key] is None
        for key in (
            "period_id",
            "parent_version_id",
            "base_revision",
            "operator",
            "reason",
            "kind",
            "inputs_snapshot",
        )
    )


@pytest.mark.parametrize("problem", ["missing", "duplicate", "wrong_weekday", "gap", "overlap"])
def test_ambiguous_calendar_is_not_automatically_bound(migration_db, problem):
    db = migration_db
    command.upgrade(migration_config(db), AB_REVISION)
    slots = calendar_rows()
    if problem == "missing":
        slots.pop()
    elif problem == "duplicate":
        slots[1]["slot_code"] = "T1"
    elif problem == "wrong_weekday":
        slots[0]["day_of_week"] = 2
    elif problem == "gap":
        for slot in slots[20:]:
            slot["exam_date"] += timedelta(weeks=1)
    else:
        slots[1]["start_time"] = "10:15"
    db.execute(sa.insert(TimeSlot), slots)
    initialize(db)
    assert db.scalar(sa.select(ExamPeriod.id)) is None
    assert db.scalar(sa.select(sa.func.count(TimeSlot.period_id))) == 0
    assert db.scalar(sa.select(sa.func.count(TimeSlot.exam_date))) == len(slots)


def test_adopt_rejects_partial_period_schema(migration_db):
    db = migration_db
    command.upgrade(migration_config(db), AB_REVISION)
    db.exec_driver_sql("DROP TABLE alembic_version")
    db.exec_driver_sql("ALTER TABLE time_slots ADD COLUMN period_id INTEGER")
    with pytest.raises(RuntimeError, match="部分升级"):
        initialize(db, adopt=AB_REVISION)
    assert "exam_periods" not in sa.inspect(db).get_table_names()
    assert "alembic_version" not in sa.inspect(db).get_table_names()


def test_reject_partial_schema_without_modifying_it(migration_db):
    db = migration_db
    db.exec_driver_sql("CREATE TABLE schedule_configs (id INTEGER PRIMARY KEY)")
    db.exec_driver_sql("INSERT INTO schedule_configs VALUES (42)")
    with pytest.raises(RuntimeError, match="不一致"):
        initialize(db, adopt=DATE_REVISION)
    assert sa.inspect(db).get_table_names() == ["schedule_configs"]
    assert db.scalar(sa.text("SELECT id FROM schedule_configs")) == 42


@pytest.mark.parametrize("has_revision", [True, False])
def test_task_upgrade_and_downgrade_preserve_managed_schedule(migration_db, has_revision):
    db = migration_db
    config = migration_config(db)
    command.upgrade(config, PERIOD_REVISION)
    seed_published_schedule(db)
    db.execute(sa.insert(TimeSlot), calendar_rows()[1:])
    version_id = db.scalar(sa.select(ScheduleVersion.id))
    period_id = db.execute(
        sa.insert(ExamPeriod).values(
            start_date=date(2026, 6, 1), weeks=2, revision=9, active_version_id=version_id
        )
    ).inserted_primary_key[0]
    db.execute(
        sa.update(TimeSlot).where(TimeSlot.exam_date.is_not(None)).values(period_id=period_id)
    )
    db.execute(
        sa.update(ScheduleVersion).values(
            period_id=period_id, base_revision=8, operator="test", inputs_snapshot='{"test":true}'
        )
    )

    def managed_rows():
        return (
            published_rows(db),
            db.execute(sa.select(ExamPeriod.__table__)).all(),
            db.execute(sa.select(ScheduleVersion.__table__)).all(),
            db.execute(
                sa.select(TimeSlot.__table__)
                .where(TimeSlot.exam_date.is_not(None))
                .order_by(TimeSlot.id)
            ).all(),
        )

    before = managed_rows()
    if not has_revision:
        db.exec_driver_sql("DROP TABLE alembic_version")
        assert PERIOD_REVISION in initialize(db, check=True)
        with pytest.raises(RuntimeError, match="无版本旧库"):
            initialize(db, adopt=TASK_REVISION)
        assert not sa.inspect(db).has_table("schedule_tasks")
    initialize(db, adopt=None if has_revision else PERIOD_REVISION)
    assert MigrationContext.configure(db).get_current_heads() == (TASK_REVISION,)
    assert db.scalar(sa.select(ScheduleTask.id)) is None
    assert managed_rows() == before
    command.downgrade(config, PERIOD_REVISION)
    assert not sa.inspect(db).has_table("schedule_tasks")
    assert managed_rows() == before
    initialize(db)
    assert compare_metadata(MigrationContext.configure(db), Base.metadata) == []
    assert managed_rows() == before


def test_task_table_enforces_deduplication_and_preserves_queue(migration_db):
    db = migration_db
    initialize(db)

    def submit(**overrides):
        values = {
            "job_id": str(uuid4()),
            "operator": "test",
            "payload": {"period_id": 17, "course_ids": [12, 13]},
            "status": "pending",
            "stage": "等待排考",
            "progress": 0,
        }
        db.execute(sa.insert(ScheduleTask).values(values | overrides))

    first = str(uuid4())
    submit(job_id=first, request_key="retry", active_key="active")
    for duplicate in (
        {"job_id": first},
        {"request_key": "retry"},
        {"active_key": "active"},
        {"progress": -1},
        {"progress": 101},
    ):
        with pytest.raises(sa.exc.IntegrityError), db.begin_nested():
            submit(**duplicate)
    db.execute(
        sa.update(ScheduleTask)
        .where(ScheduleTask.job_id == first)
        .values(status="completed", active_key=None, progress=100, result={"version_id": 42})
    )
    submit(operator="another", request_key="retry", active_key="active")
    submit()
    submit()
    initialize(db)
    rows = db.execute(sa.select(ScheduleTask.__table__).order_by(ScheduleTask.id)).mappings().all()
    assert len(rows) == 4
    assert rows[0]["result"] == {"version_id": 42}
    assert rows[1]["stage"] == "等待排考"
    assert rows[1]["payload"] == {"period_id": 17, "course_ids": [12, 13]}
    assert rows[1]["result"] is None
    assert rows[2]["active_key"] is rows[3]["active_key"] is None


@pytest.mark.parametrize("revision", [AB_REVISION, PERIOD_REVISION])
def test_adopt_rejects_partial_task_schema(migration_db, revision):
    db = migration_db
    command.upgrade(migration_config(db), revision)
    db.exec_driver_sql("DROP TABLE alembic_version")
    db.exec_driver_sql("CREATE TABLE schedule_tasks (id INTEGER PRIMARY KEY)")
    db.exec_driver_sql("INSERT INTO schedule_tasks VALUES (42)")
    with pytest.raises(RuntimeError, match="不一致|部分升级|缺失列"):
        initialize(db, adopt=revision)
    assert not sa.inspect(db).has_table("alembic_version")
    assert db.scalar(sa.text("SELECT id FROM schedule_tasks")) == 42
