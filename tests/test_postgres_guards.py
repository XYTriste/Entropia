"""在显式提供的独立 PostgreSQL 测试库中验证并发请求和真实事务锁。"""

import asyncio
import os
from uuid import uuid4

import pytest
import sqlalchemy as sa
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app
from app.models import (
    ExamPeriod,
    Exam,
    ScheduleVersion,
    AuditLog,
    Class,
    Classroom,
    Course,
    CourseClass,
    Major,
    Teacher,
    TimeSlot,
)
from app.models.teacher import TeacherType
from scripts.init_db import initialize

TEST_URL = os.getenv("SCHEDULER_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not TEST_URL, reason="需要独立 PostgreSQL 测试库")


@pytest.fixture
async def pg_sessions(monkeypatch):
    """每个请求独立连接，只使用本次创建的随机 schema。"""
    url = sa.engine.make_url(TEST_URL)
    assert url.get_backend_name() == "postgresql"
    schema = f"test_guards_{uuid4().hex}"
    sync = sa.create_engine(url, poolclass=sa.pool.NullPool)
    engine = create_async_engine(
        url.set(drivername="postgresql+asyncpg"),
        connect_args={"server_settings": {"search_path": schema, "lock_timeout": "5s"}},
    )
    sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)

    async def request_db():
        async with sessions() as db:
            try:
                yield db
                await db.commit()
            except Exception:
                await db.rollback()
                raise

    monkeypatch.setitem(app.dependency_overrides, get_db, request_db)
    with sync.begin() as conn:
        conn.execute(sa.schema.CreateSchema(schema))
        conn.exec_driver_sql(f'SET LOCAL search_path TO "{schema}"')
        assert conn.scalar(sa.text("SELECT current_schema()")) == schema
        initialize(conn)
    try:
        async with engine.connect() as conn:
            assert await conn.scalar(sa.text("SELECT current_schema()")) == schema
        yield sessions
    finally:
        await engine.dispose()
        with sync.begin() as conn:
            conn.execute(sa.schema.DropSchema(schema, cascade=True))
        sync.dispose()


async def test_concurrent_calendars_and_drafts(pg_sessions, access_codes):
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test", auth=access_codes["admin"]
    ) as client:
        url = "/api/time-slots/generate"
        week = {"start_date": "2026-06-01", "weeks": 1}
        responses = await asyncio.gather(client.post(url, json=week), client.post(url, json=week))
        assert [r.status_code for r in responses] == [200, 200]
        assert responses[0].json()["data"] == responses[1].json()["data"]
        assert sum("复用" in r.json()["message"] for r in responses) == 1
        different = await client.post(url, json={**week, "weeks": 2})
        assert different.status_code == 409
        async with pg_sessions.begin() as db:
            assert await db.scalar(sa.select(sa.func.count()).select_from(TimeSlot)) == 40
            major, course = Major(name="模拟专业"), Course(name="模拟课程")
            db.add_all([major, course, Classroom(name="模拟教室", capacity=50)])
            await db.flush()
            group = Class(name="模拟班级", major_id=major.id, grade=1, student_count=25)
            db.add(group)
            await db.flush()
            db.add(CourseClass(course_id=course.id, class_id=group.id, grade=1))
            for i in range(6):
                role = TeacherType.FULL_TIME if i < 3 else TeacherType.PART_TIME
                db.add(Teacher(name=f"模拟教师{i}", teacher_type=role, max_slots=3))

        async def create_draft():
            response = await client.post("/api/scheduler/run", json={})
            assert response.status_code == 200
            job = response.json()["data"]
            assert job["status"] == "completed", job
            assert job["result"]["validation_status"] == "passed"
            assert job["result"]["publishable"] is True
            return job["result"]["version_id"]

        first, second = await asyncio.gather(create_draft(), create_draft())
        assert first != second
        assert (await client.post(f"/api/scheduler/apply/{first}")).status_code == 409
        assert (
            await client.post("/api/import-export/clear-data", json={"confirm": True})
        ).status_code == 409
        async with pg_sessions() as db:
            assert await db.scalar(sa.select(sa.func.count()).select_from(Course)) == 1
            actors = (await db.scalars(sa.select(AuditLog.operator))).all()
            assert actors == ["test-admin"] * 4

        # 同一个基线的两个草稿独立连接抢占发布，只有一个成功。
        async def publish(version_id, revision):
            return await client.post(
                f"/api/scheduler/apply/{version_id}",
                json={"expected_revision": revision, "reason": "并发演练"},
            )

        results = await asyncio.gather(publish(first, 0), publish(second, 0))
        assert sorted(r.status_code for r in results) == [200, 409], [r.text for r in results]
        winner = first if results[0].status_code == 200 else second
        assert (await publish(winner, 0)).json()["data"]["replayed"]
        async with pg_sessions() as db:
            period = await db.scalar(sa.select(ExamPeriod))
            assert period.active_version_id == winner and period.revision == 1
            assert await db.scalar(sa.select(sa.func.sum(Teacher.current_slots))) == 4
            assert await db.scalar(sa.select(sa.func.count()).select_from(Exam)) == 1
            assert (
                await db.scalar(
                    sa.select(sa.func.count())
                    .select_from(AuditLog)
                    .where(AuditLog.action == "publish")
                )
                == 1
            )
        third = await create_draft()
        assert (await publish(third, 1)).status_code == 200
        rollback = await client.post(
            f"/api/scheduler/rollback/{winner}",
            json={"expected_revision": 2, "reason": "跨会话回滚"},
        )
        assert rollback.status_code == 200, rollback.text
        async with pg_sessions() as db:
            assert await db.scalar(sa.select(ExamPeriod.active_version_id)) == winner
            assert await db.scalar(sa.select(ExamPeriod.revision)) == 3
            assert (await db.get(ScheduleVersion, third)).status.value == "archived"
            assert await db.scalar(sa.select(sa.func.sum(Teacher.current_slots))) == 4
