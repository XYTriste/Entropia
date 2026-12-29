"""在显式提供的独立 PostgreSQL 测试库中验证并发请求和真实事务锁。"""

import asyncio
import os
from uuid import uuid4

import pytest
import sqlalchemy as sa
from httpx import ASGITransport
from tests.task_client import TaskClient, solve_in_test
from app.services.schedule_worker import run_once
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app
from app.models import (
    ExamPeriod,
    Exam,
    ScheduleTask,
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
from app.services.current_schedule import check_current
from scripts.init_db import initialize
from tests.io_sample import sample_workbook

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
    async with TaskClient(
        sessions=pg_sessions,
        transport=ASGITransport(app=app),
        base_url="http://test",
        auth=access_codes["admin"],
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
            response = await client.generate({})
            assert response.status_code == 200
            job = response.json()["data"]
            assert job["status"] == "completed", job
            assert job["result"]["validation_status"] == "passed"
            assert job["result"]["publishable"] is True
            return job["result"]["version_id"]

        # 两次相同的提交只占一条队列记录，两个独立 worker 仅能领取一次。
        responses = await asyncio.gather(
            client.post("/api/scheduler/run", json={"request_key": "tab-a"}),
            client.post("/api/scheduler/run", json={"request_key": "tab-b"}),
        )
        assert [r.status_code for r in responses] == [202, 202]
        job_id = responses[0].json()["data"]["job_id"]
        assert job_id == responses[1].json()["data"]["job_id"]
        taken = await asyncio.gather(
            run_once(pg_sessions, solver=solve_in_test), run_once(pg_sessions, solver=solve_in_test)
        )
        assert sorted(taken) == [False, True]
        status = (await client.get(f"/api/scheduler/status/{job_id}")).json()["data"]
        assert status["status"] == "completed", status
        first = status["result"]["version_id"]
        for key in ("tab-a", "tab-b"):
            retry = await client.post("/api/scheduler/run", json={"request_key": key})
            assert retry.json()["data"]["result"]["version_id"] == first
        # 用户完成后有意再生成一份，继续验收两个候选草稿同时发布的互斥性。
        second = await create_draft()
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


async def test_io_concurrency_and_sql_roundtrip(pg_sessions, access_codes):
    """真实并发导入、跨会话导出，核对生成的 SQL 可在同结构空考表复原一次。"""
    async with TaskClient(
        sessions=pg_sessions,
        transport=ASGITransport(app=app),
        base_url="http://test",
        auth=access_codes["admin"],
    ) as client:
        url = "/api/import-export/import-excel-all"
        files = {"file": ("demo.xlsx", sample_workbook())}
        preview = await client.post(url, files=files, params={"dry_run": True})
        assert preview.json()["data"]["valid_count"] == 12
        responses = await asyncio.gather(
            client.post(url, files=files), client.post(url, files=files)
        )
        assert all(r.status_code == 200 for r in responses)
        assert sorted(r.json()["data"]["success_count"] for r in responses) == [0, 12]
        async with pg_sessions() as db:
            for model, count in ((AuditLog, 1), (Major, 1), (Teacher, 6), (CourseClass, 1)):
                assert await db.scalar(sa.select(sa.func.count()).select_from(model)) == count
        week = {"start_date": "2026-06-01", "weeks": 2}
        response = await client.post("/api/time-slots/generate", json=week)
        assert response.status_code == 200, response.text
        job = (await client.generate({})).json()["data"]
        assert job["status"] == "completed", job
        vid = job["result"]["version_id"]
        detail = (await client.get(f"/api/scheduler/versions/{vid}")).json()["data"]
        result = await client.get("/api/import-export/export/sql", params={"version_id": vid})
        assert result.status_code == 200, result.text[:200]
        # 只删除本次测试新建的草稿，基础资料与时段原样保留。
        assert (await client.delete(f"/api/scheduler/versions/{vid}")).status_code == 200

    async with pg_sessions() as db:
        schema = await db.scalar(sa.text("SELECT current_schema()"))
        assert schema.startswith("test_guards_")
    # 使用独立连接执行完整 PostgreSQL 文件（脚本自带 BEGIN / COMMIT）。
    engine = sa.create_engine(TEST_URL, poolclass=sa.pool.NullPool, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql(f'SET search_path TO "{schema}"')
            assert conn.scalar(sa.text("SELECT current_schema()")) == schema
            conn.exec_driver_sql(result.text)
            with pytest.raises(sa.exc.IntegrityError, match="target_must_be_empty"):
                conn.exec_driver_sql(result.text)
            conn.exec_driver_sql("ROLLBACK")
        async with pg_sessions() as db:
            await check_current(db, detail["snapshot"])
            assert not await db.scalar(sa.select(ScheduleVersion.id))
            assert not await db.scalar(sa.select(ExamPeriod.active_version_id))
    finally:
        engine.dispose()


async def test_concurrent_cancel_while_final_write_is_blocked(pg_sessions, access_codes):
    """推迟保存事务，验证取消可在独立连接上抢先落库，且不会生成草稿或触碰实表。"""
    async with TaskClient(
        sessions=pg_sessions,
        transport=ASGITransport(app=app),
        base_url="http://test",
        auth=access_codes["operator"],
    ) as client:
        response = await client.post(
            "/api/import-export/import-excel-all", files={"file": ("demo.xlsx", sample_workbook())}
        )
        assert response.json()["data"]["committed"]
        response = await client.post(
            "/api/time-slots/generate", json={"start_date": "2026-06-01", "weeks": 1}
        )
        assert response.status_code == 200
        request = await client.post("/api/scheduler/run", json={"request_key": "race"})
        job_id = request.json()["data"]["job_id"]
        async with pg_sessions.begin() as barrier:
            await barrier.execute(sa.text("LOCK TABLE time_slots IN SHARE MODE"))
            worker = asyncio.create_task(run_once(pg_sessions, solver=solve_in_test))
            try:
                async with asyncio.timeout(4):
                    while await barrier.scalar(sa.select(ScheduleTask.progress)) != 95:
                        if worker.done():
                            pytest.fail("任务未停在保存前")
                        await asyncio.sleep(0.02)
                cancel = await client.post(f"/api/scheduler/cancel/{job_id}")
                assert cancel.json()["data"]["status"] == "cancelled"
            finally:
                await barrier.commit()
                await worker
        response = await client.get(f"/api/scheduler/status/{job_id}")
        assert response.json()["data"]["status"] == "cancelled"
        async with pg_sessions() as db:
            assert await db.scalar(sa.select(ScheduleVersion.id)) is None
            assert await db.scalar(sa.select(Exam.id)) is None
            assert await db.scalar(sa.select(sa.func.sum(Teacher.current_slots))) == 0
            assert (
                await db.scalar(
                    sa.select(AuditLog.operator).where(AuditLog.action == "schedule_cancel")
                )
                == "test-operator"
            )
