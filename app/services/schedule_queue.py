"""数据库任务队列。短事务登记、去重及取消，任务状态与草稿引用一并持久化。"""

from dataclasses import asdict
from datetime import datetime
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, ScheduleRequest, ScheduleTask, ScheduleVersion
from app.models.base import CN_TZ
from app.schemas.task import ScheduleRunRequest
from app.services.data_guard import lock_schedule_inputs
from app.services.exam_periods import resolve_period
from app.services.schedule_inputs import fingerprint, read_inputs
from app.services.versioning import reviewed_detail, version_state

ACTIVE = ("pending", "running")


def now():
    return datetime.now(CN_TZ)


def _iso(value):
    if value is not None:
        # SQLite 测试库会去掉时区，PostgreSQL 按 UTC 返回。
        return (
            (value if value.tzinfo else value.replace(tzinfo=CN_TZ)).astimezone(CN_TZ).isoformat()
        )


def input_hash(inputs, state):
    return fingerprint([inputs.freeze({}), asdict(state)])


def audit(db, task, action):
    db.add(
        AuditLog(
            action=action,
            entity_type="schedule_task",
            entity_id=task.id,
            operator=db.info["operator"],
            reason=f"排考任务 {task.job_id}",
            created_at=now(),
        )
    )


async def find_job(db, job_id, *, admin=False):
    query = select(ScheduleTask).where(ScheduleTask.job_id == job_id)
    if not admin:
        query = query.where(ScheduleTask.operator == db.info["operator"])
    task = await db.scalar(query.execution_options(populate_existing=True))
    if not task:
        raise HTTPException(404, "排考任务不存在")
    return task


async def enqueue(db: AsyncSession, request: ScheduleRunRequest) -> ScheduleTask:
    operator = db.info["operator"]
    payload = request.model_dump(mode="json", exclude={"request_key"})
    if payload["course_ids"]:
        payload["course_ids"].sort()
    request_hash = fingerprint(payload)

    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert

    async def replay():
        if not request.request_key:
            return None
        row = (
            await db.execute(
                select(ScheduleTask, ScheduleRequest.request_hash)
                .join(ScheduleRequest, ScheduleTask.id == ScheduleRequest.task_id)
                .where(
                    ScheduleRequest.operator == operator,
                    ScheduleRequest.request_key == request.request_key,
                )
                .execution_options(populate_existing=True)
            )
        ).one_or_none()
        if row and row.request_hash != request_hash:
            raise HTTPException(409, "该请求编号已用于不同排考参数，请重新提交。")
        return row[0] if row else None

    async def remember(task):
        if request.request_key:
            # 后提交的页面可能在收到去重结果前断线。即使任务随后结束，原编号也必须可重放。
            stmt = insert(ScheduleRequest).values(
                operator=operator,
                task_id=task.id,
                request_key=request.request_key,
                request_hash=request_hash,
            )
            if not await db.scalar(stmt.on_conflict_do_nothing().returning(ScheduleRequest.id)):
                existing = await replay()
                if not existing or existing.id != task.id:
                    raise HTTPException(409, "提交编号已绑定其他任务，请重新核对。")
        return task

    await lock_schedule_inputs(db)
    if existing := await replay():
        return existing
    period = await resolve_period(db, request.period_id)
    payload["period_id"] = period.id if period else None
    active_key = fingerprint([operator, payload])

    async def active():
        return await db.scalar(
            select(ScheduleTask)
            .where(ScheduleTask.active_key == active_key)
            .execution_options(populate_existing=True)
        )

    if existing := await active():
        return await remember(existing)

    # 在排队期间也检测资料和父版本变化。仅存摘要，不把学生或教师名单放进请求表。
    baseline = error = None
    try:
        if not period:
            raise ValueError("请先生成考试批次及带日期的时段")
        inputs = await read_inputs(db, period.id)
        baseline = input_hash(inputs, await version_state(db, verify_projection=True))
    except ValueError as exc:
        error = str(exc)

    # 并发提交可能同时通过前置查询。由两个唯一索引裁决，冲突者复用先写入的任务。
    stmt = insert(ScheduleTask).values(
        job_id=str(uuid4()),
        operator=operator,
        request_key=request.request_key,
        active_key=active_key if not error else None,
        payload=payload,
        input_hash=baseline,
        status="failed" if error else "pending",
        progress=0,
        stage="输入检查失败" if error else "等待后台排考",
        error=error,
        finished_at=now() if error else None,
    )
    task = await db.scalar(stmt.on_conflict_do_nothing().returning(ScheduleTask))
    if task is None:
        task = await replay() or await active()
        if not task:
            raise HTTPException(409, "重复请求已处理，请刷新任务与版本列表。")
        return await remember(task)
    audit(db, task, "schedule_submit")
    return await remember(task)


async def cancel_job(db, job_id, *, admin):
    task = await find_job(db, job_id, admin=admin)
    # 与完成事务竞争同一行。只有从活动状态成功切换才记录一次取消。
    changed = await db.scalar(
        update(ScheduleTask)
        .where(ScheduleTask.id == task.id, ScheduleTask.status.in_(ACTIVE))
        .values(status="cancelled", stage="已取消", finished_at=now(), active_key=None)
        .returning(ScheduleTask.id)
        .execution_options(synchronize_session=False)
    )
    if changed:
        audit(db, task, "schedule_cancel")
    return await find_job(db, job_id, admin=admin)


async def job_data(db, task, *, skip_missing=False):
    result = None
    if task.result:
        saved = task.result
        version = await db.get(ScheduleVersion, saved["version_id"], populate_existing=True)
        if not version or version.version_no != saved["version_no"]:
            if skip_missing:
                return None
            raise HTTPException(404, "任务对应的草稿已删除")
        state = await version_state(db, verify_projection=True)
        # 从真实版本重查校验状态，避免发布或人工修改后沿用旧的可发布标志。
        detail = await reviewed_detail(db, version, state)
        report = detail.get("validation") or {}
        result = {
            **saved,
            **detail,
            "violations": [issue["message"] for issue in report.get("issues", [])],
        }
    return {
        "job_id": task.job_id,
        "request_key": task.request_key,
        "period_id": task.payload["period_id"],
        "status": task.status,
        "progress": task.progress,
        "stage": task.stage,
        "created_at": _iso(task.created_at),
        "started_at": _iso(task.started_at),
        "finished_at": _iso(task.finished_at),
        "error": task.error,
        "result": result,
    }
