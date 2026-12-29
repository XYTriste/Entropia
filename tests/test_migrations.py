"""迁移回归。默认只用 SQLite 内存库，可显式指定独立的 PostgreSQL 测试库。"""

import json
import os
from datetime import date, datetime, timezone
from io import StringIO
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.models import Base, ScheduleConfig, TimeSlot
from scripts.init_db import AB_REVISION, DATE_REVISION, initialize, migration_config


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
    assert MigrationContext.configure(db).get_current_heads() == (AB_REVISION,)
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
    assert MigrationContext.configure(db).get_current_heads() == (AB_REVISION,)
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
        if table.name == "schedule_configs":
            continue
        query = table.select().order_by(table.c.id)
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
    assert AB_REVISION in initialize(db, check=True)
    with pytest.raises(RuntimeError, match="无版本旧库"):
        initialize(db)
    assert "alembic_version" not in sa.inspect(db).get_table_names()
    initialize(db, adopt=AB_REVISION)
    assert MigrationContext.configure(db).get_current_heads() == (AB_REVISION,)
    with pytest.raises(RuntimeError, match="重复接管"):
        initialize(db, adopt=AB_REVISION)


def test_reject_partial_schema_without_modifying_it(migration_db):
    db = migration_db
    db.exec_driver_sql("CREATE TABLE schedule_configs (id INTEGER PRIMARY KEY)")
    db.exec_driver_sql("INSERT INTO schedule_configs VALUES (42)")
    with pytest.raises(RuntimeError, match="不一致"):
        initialize(db, adopt=DATE_REVISION)
    assert sa.inspect(db).get_table_names() == ["schedule_configs"]
    assert db.scalar(sa.text("SELECT id FROM schedule_configs")) == 42
