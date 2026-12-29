"""真实排考任务队列、截止时间和原子保存。数据库随用例隔离。"""

import asyncio
from datetime import timedelta
from multiprocessing import active_children

import pytest
from sqlalchemy import func, select, update

from app.config import get_settings
from app.engine.solver_process import solve_isolated
from app.models import AuditLog, Course, Exam, ScheduleTask, ScheduleVersion
from app.services.schedule_queue import now
from app.services.schedule_worker import STALE_SECONDS, claim_next, run_once
from tests.task_client import solve_in_test

URL = "/api/scheduler"


async def submit(client, body=None, **kwargs):
    response = await client.post(URL + "/run", json=body or {}, **kwargs)
    assert response.status_code == 202, response.text
    return response.json()["data"]


async def status(client, job, **kwargs):
    response = await client.get(f"{URL}/status/{job['job_id']}", **kwargs)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def cancel(client, job, **kwargs):
    response = await client.post(f"{URL}/cancel/{job['job_id']}", **kwargs)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def assert_empty(db):
    assert not await db.scalar(select(ScheduleVersion.id))
    assert not await db.scalar(select(Exam.id))


async def test_submit_persist_replay_and_delete(client, db_session, full_inputs):
    assert (await client.get(URL + "/latest")).json()["data"] is None
    payload = {"request_key": "repeat-1"}
    job = await submit(client, payload)
    assert job["status"] == "pending" and job["progress"] == 0
    assert job["result"] is None and not job["started_at"] and job["period_id"]
    assert job["request_key"] == "repeat-1"
    assert await submit(client, payload) == job
    second_tab = {"request_key": "other-tab", "period_id": job["period_id"]}
    assert await submit(client, second_tab) == job
    assert await submit(client) == job
    assert (await client.get(URL + "/latest")).json()["data"] == job
    assert (await client.post(URL + "/run", json={**payload, "max_days": 2})).status_code == 409
    await assert_empty(db_session)
    assert await run_once(client.sessions, solver=solve_in_test)
    completed = await status(client, job)
    assert completed["status"] == "completed" and completed["progress"] == 100
    assert completed["started_at"] <= completed["finished_at"]
    assert completed["result"]["operator"] == "test-admin"
    assert await submit(client, payload) == completed
    assert await submit(client, second_tab) == completed
    assert await cancel(client, job) == completed
    assert not await run_once(client.sessions, solver=solve_in_test)
    assert await db_session.scalar(select(func.count()).select_from(ScheduleVersion)) == 1
    assert not await db_session.scalar(select(Exam.id))
    assert (
        await db_session.scalar(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == "schedule_submit")
        )
        == 1
    )
    vid = completed["result"]["version_id"]
    assert (await client.delete(f"{URL}/versions/{vid}")).status_code == 200
    assert (await client.get(f"{URL}/status/{job['job_id']}")).status_code == 404
    assert (await client.get(URL + "/latest")).json()["data"] is None


async def test_ownership_and_queued_cancel(client, db_session, full_inputs, access_codes):
    job = await submit(client, auth=access_codes["operator"])
    assert (await client.get(URL + "/latest")).json()["data"] is None
    assert await status(client, job, auth=access_codes["operator"]) == job
    assert await status(client, job) == job  # 管理员可以代查。
    other = await submit(client)
    assert other["job_id"] != job["job_id"]
    for role in ("viewer", "exporter", "operator"):
        for action, method in (("status", "get"), ("cancel", "post")):
            res = await getattr(client, method)(
                f"{URL}/{action}/{other['job_id']}", auth=access_codes[role]
            )
            assert res.status_code == (403 if action == "cancel" and role != "operator" else 404)
    assert (await cancel(client, job, auth=access_codes["operator"]))["status"] == "cancelled"
    assert (await cancel(client, job))["status"] == "cancelled"
    await cancel(client, other)
    assert not await run_once(client.sessions, solver=solve_in_test)
    await assert_empty(db_session)
    operators = (
        await db_session.scalars(
            select(AuditLog.operator)
            .where(AuditLog.action == "schedule_cancel")
            .order_by(AuditLog.id)
        )
    ).all()
    assert operators == ["test-operator", "test-admin"]


@pytest.mark.parametrize("when", ["during", "saving"])
async def test_cancel_wins_over_late_result(client, db_session, full_inputs, monkeypatch, when):
    job = await submit(client)

    async def solve(engine, args, progress):
        await progress(55, "正在分配固定监考与巡考")
        current = await status(client, job)
        assert current["progress"] == 55 and current["status"] == "running"
        if when == "during":
            await cancel(client, job)
        return engine.run(**args)

    async def cancel_before_write(db, *, exclusive):
        assert exclusive
        await cancel(client, job)

    if when == "saving":
        monkeypatch.setattr(
            "app.services.schedule_worker.lock_schedule_inputs", cancel_before_write
        )
    assert await run_once(client.sessions, solver=solve)
    result = await status(client, job)
    assert result["status"] == "cancelled" and result["finished_at"] and not result["result"]
    await assert_empty(db_session)


async def test_inputs_changed_while_waiting(client, db_session, full_inputs):
    job = await submit(client)
    await db_session.execute(update(Course).values(name="已修改"))
    await db_session.commit()
    assert await run_once(client.sessions, solver=solve_in_test)
    result = await status(client, job)
    assert result["status"] == "failed" and "变更" in result["error"]
    await assert_empty(db_session)


@pytest.mark.parametrize("outcome", ["timed_out", "failed", "save_error"])
async def test_error_releases_key_and_rolls_back(
    client, db_session, full_inputs, monkeypatch, outcome
):
    job = await submit(client)

    async def broken(engine, args, progress):
        if outcome == "failed":
            raise RuntimeError("secret-internal-message")
        if outcome == "timed_out":
            await asyncio.sleep(20)
        return engine.run(**args)

    def reject(*args, **kwargs):
        raise RuntimeError("secret-internal-message")

    if outcome == "save_error":
        monkeypatch.setattr("app.services.schedule_worker.build_version", reject)
    assert await run_once(
        client.sessions, solver=broken, timeout_seconds=0.2 if outcome == "timed_out" else 30
    )
    result = await status(client, job)
    assert result["status"] == ("timed_out" if outcome == "timed_out" else "failed")
    assert result["error"] and "secret" not in result["error"] and not result["result"]
    await assert_empty(db_session)
    assert (await submit(client))["job_id"] != job["job_id"]


@pytest.mark.parametrize("running", [False, True])
async def test_worker_restart_expires_lost_jobs(client, db_session, full_inputs, running):
    job = await submit(client)
    if running:
        assert await claim_next(client.sessions)
        stamp = {"heartbeat_at": now() - timedelta(seconds=STALE_SECONDS + 10)}
    else:
        cutoff = get_settings().JOB_QUEUE_TIMEOUT_SECONDS
        stamp = {"created_at": now() - timedelta(seconds=cutoff + 10)}
    await db_session.execute(update(ScheduleTask).values(**stamp))
    await db_session.commit()
    assert not await run_once(client.sessions, solver=solve_in_test)
    result = await status(client, job)
    assert result["status"] == ("failed" if running else "timed_out")
    assert ("心跳" if running else "等待") in result["error"]
    assert (await submit(client))["job_id"] != job["job_id"]
    await assert_empty(db_session)


class SlowEngine:
    def run(self, progress):
        import time

        progress(55, "测试等待")
        time.sleep(60)


async def test_real_solver_process_can_be_interrupted():
    before = {p.pid for p in active_children()}

    async def interrupt(percent=None, stage=None):
        if percent == 55:
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(solve_isolated(SlowEngine(), {}, interrupt), timeout=20)
    assert {p.pid for p in active_children()} <= before


async def test_real_process_progress_and_draft(client, full_inputs):
    job = await submit(client)
    observed = []

    async def monitor(engine, args, progress):
        async def check(*values):
            await progress(*values)
            if values:
                current = await status(client, job)
                observed.append((current["progress"], current["stage"]))

        return await solve_isolated(engine, args, check)

    assert await run_once(client.sessions, solver=monitor)
    result = await status(client, job)
    assert result["status"] == "completed", result
    assert result["result"]["validation_status"] == "passed"
    assert [n for n, _ in observed] == [15, 50, 55, 85]
    assert "1/1" in observed[1][1]
