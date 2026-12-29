"""后台领取排考任务。读入、求解、核对和保存之间不跨阶段持有连接或写锁。"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from time import monotonic

from fastapi import HTTPException
from sqlalchemy import select, update

from app.config import get_settings
from app.engine.solver_process import solve_isolated
from app.models import ScheduleTask
from app.schemas.task import ScheduleRunRequest
from app.services.data_guard import lock_schedule_inputs
from app.services.schedule_inputs import read_inputs
from app.services.schedule_queue import input_hash, now
from app.services.version_snapshot import make_snapshot
from app.services.versioning import build_version, get_version, verify_version, version_state

logger = logging.getLogger(__name__)
STALE_SECONDS = 60
CHANGED = "排考期间基础资料已删除或变更，或现行版本、日历、配置已调整，请重新生成草稿"


class Stopped(Exception):
    """取消或过期处理已先提交，绝不能继续写入。"""


@dataclass(frozen=True)
class Claim:
    id: int
    operator: str
    payload: dict
    baseline: str


def _running(task_id):
    return update(ScheduleTask).where(ScheduleTask.id == task_id, ScheduleTask.status == "running")


async def expire_stale(db):
    """过期任务显式结束。旧进程即使恢复，也无法从终态写回草稿。"""
    instant = now()
    await db.execute(
        update(ScheduleTask)
        .where(
            ScheduleTask.status == "running",
            ScheduleTask.heartbeat_at < instant - timedelta(seconds=STALE_SECONDS),
        )
        .values(
            status="failed",
            stage="后台执行中断",
            active_key=None,
            finished_at=instant,
            error="后台进程心跳中断，请核对后重新提交。",
        )
    )
    await db.execute(
        update(ScheduleTask)
        .where(
            ScheduleTask.status == "pending",
            ScheduleTask.created_at
            < instant - timedelta(seconds=get_settings().JOB_QUEUE_TIMEOUT_SECONDS),
        )
        .values(
            status="timed_out",
            stage="排队超时",
            active_key=None,
            finished_at=instant,
            error="等待排考时间过长，请检查后台进程后重新提交。",
        )
    )


async def claim_next(sessions):
    """多进程按排队顺序领取。跳过其他进程已锁定的行，领取与状态修改使用同一条语句。"""
    async with sessions.begin() as db:
        await expire_stale(db)
        first = (
            select(ScheduleTask.id)
            .where(ScheduleTask.status == "pending")
            .order_by(ScheduleTask.id)
            .limit(1)
            .with_for_update(skip_locked=True)
            .scalar_subquery()
        )
        start = now()
        task = await db.scalar(
            update(ScheduleTask)
            .where(ScheduleTask.id == first, ScheduleTask.status == "pending")
            .values(
                status="running",
                stage="正在读取批次与排考资料",
                progress=5,
                started_at=start,
                heartbeat_at=start,
            )
            .returning(ScheduleTask)
            .execution_options(synchronize_session=False)
        )
        if task:
            return Claim(task.id, task.operator, task.payload, task.input_hash)
    return None


async def _prepare(db, req, inputs, state):
    by_id = {c.id: c for c in inputs.courses}
    if not by_id:
        raise ValueError("没有可用的课程")
    if req.course_ids and (
        len(set(req.course_ids)) != len(req.course_ids) or not set(req.course_ids) <= by_id.keys()
    ):
        raise ValueError("所选课程重复、不存在或已停用")
    selected = set(req.course_ids or by_id)
    if req.strategy != "full":
        selected = {
            cid for cid in selected if by_id[cid].course_type == req.strategy.removesuffix("_only")
        }
    if not selected:
        raise ValueError("所选范围内没有可排课程")
    if not inputs.classrooms:
        raise ValueError("没有可用的教室")
    if (
        req.exam_start_date and req.exam_start_date.isoformat() != inputs.calendar["start_date"]
    ) or (req.exam_weeks and req.exam_weeks != inputs.calendar["weeks"]):
        raise ValueError("考试起始日期或周数与已有日历不一致")
    full = req.strategy == "full" and selected == by_id.keys()
    kind = "full" if full else "partial"
    retained = []
    inherited = {}
    if state.active_id and state.period_id == inputs.period_id and not state.blocked:
        active = await get_version(db, state.active_id)
        _, parent_inputs, _, exams = await verify_version(db, active, check_config=False)
        # AB 两卷是一个整体，任一卷锁定则保留整门课。
        locked = {e.course_id for e in exams if e.is_locked}
        retained = [e for e in exams if e.course_id not in selected or e.course_id in locked]
        if not full:
            kind = "derived"
            inherited = parent_inputs["overrides"]
    checked = [c for c in inputs.courses if c.id in selected or kind == "derived"]
    return kind, checked, retained, inherited


async def _read(sessions, claim, req):
    async with sessions() as db:
        inputs = await read_inputs(db, req.period_id)
        state = await version_state(db, verify_projection=True)
        if input_hash(inputs, state) != claim.baseline:
            raise ValueError(CHANGED)
        kind, checked, retained, inherited = await _prepare(db, req, inputs, state)
    overrides = inherited | req.model_dump(
        include={
            "fixed_teachers_per_room",
            "enable_max_days_constraint",
            "enable_day_continuity_constraint",
            "max_days",
        },
        exclude_none=True,
    )
    arguments = dict(
        courses=checked,
        classrooms=inputs.classrooms,
        teachers=inputs.teachers,
        time_slots=inputs.slots,
        exam_start_date=date.fromisoformat(inputs.calendar["start_date"]),
        exam_weeks=inputs.calendar["weeks"],
        retained_exams=retained,
    )
    return inputs, state, kind, overrides, arguments


async def _execute(sessions, claim, solver):
    heartbeat = monotonic()

    async def progress(percent=None, stage=None):
        nonlocal heartbeat
        async with sessions.begin() as db:
            if percent is None and monotonic() - heartbeat < 5:
                if (
                    await db.scalar(select(ScheduleTask.status).where(ScheduleTask.id == claim.id))
                    != "running"
                ):
                    raise Stopped
                return
            stmt = _running(claim.id).values(heartbeat_at=now())
            if percent is not None:
                stmt = stmt.values(stage=stage, progress=percent)
            if not await db.scalar(stmt.returning(ScheduleTask.id)):
                raise Stopped
            heartbeat = monotonic()

    req = ScheduleRunRequest.model_validate(claim.payload)
    inputs, state, kind, overrides, arguments = await _read(sessions, claim, req)
    frozen = inputs.freeze(overrides)
    await progress(10, "资料已核对，正在启动求解器")
    result = await solver(inputs.engine(overrides), arguments, progress)
    await progress(95, "正在复查资料与版本")
    snapshot = make_snapshot(
        inputs,
        frozen,
        result,
        scope={"strategy": req.strategy, "course_ids": req.course_ids},
        kind=kind,
        revision=state.revision,
        parent_id=state.active_id,
        checked_courses=arguments["courses"],
    )
    async with sessions.begin() as db:
        await lock_schedule_inputs(db, exclusive=True)
        try:
            current = await read_inputs(db, inputs.period_id)
        except ValueError as exc:
            raise ValueError(CHANGED) from exc
        if (
            current.freeze(overrides) != frozen
            or await version_state(db, verify_projection=True) != state
        ):
            raise ValueError(CHANGED)

        # 最后一次条件写入是取消与保存的分界。取消先提交则整段事务退出，不插入草稿。
        task = await db.scalar(
            _running(claim.id)
            .values(
                status="completed" if result.success else "completed_with_violations",
                progress=100,
                stage="草稿已保存" if result.success else "草稿已保存，存在约束问题",
                finished_at=now(),
                active_key=None,
            )
            .returning(ScheduleTask)
        )
        if task is None:
            raise Stopped
        db.info["operator"] = claim.operator
        version = build_version(
            db,
            snapshot,
            frozen,
            description=f"自动排考草稿（{len(arguments['courses'])} 门课程）",
            reason="自动排考" if kind != "derived" else "从现行版本局部重排",
        )
        db.add(version)
        await db.flush()
        task.result = {
            "version_id": version.id,
            "version_no": version.version_no,
            "exams_scheduled": len(result.exams),
            "solve_time": f"{result.solve_time:.2f}s",
        }


async def _fail(sessions, claim, error, *, timeout=False):
    async with sessions.begin() as db:
        await db.execute(
            _running(claim.id).values(
                status="timed_out" if timeout else "failed",
                stage="执行超时" if timeout else "排考失败",
                finished_at=now(),
                active_key=None,
                error=error,
            )
        )


async def run_once(sessions, *, solver=solve_isolated, timeout_seconds=None):
    """领取至多一个任务。返回 False 表示队列暂时为空。"""
    claim = await claim_next(sessions)
    if claim is None:
        return False
    try:
        async with asyncio.timeout(timeout_seconds or get_settings().JOB_TIMEOUT_SECONDS):
            await _execute(sessions, claim, solver)
    except Stopped:
        pass
    except TimeoutError:
        await _fail(sessions, claim, "排考执行超时，请核对规模和排考条件后重试。", timeout=True)
    except asyncio.CancelledError:
        await _fail(sessions, claim, "后台进程已停止，请重新提交。")
        raise
    except HTTPException as exc:
        await _fail(sessions, claim, str(exc.detail))
    except ValueError as exc:
        await _fail(sessions, claim, str(exc))
    except Exception:
        logger.exception("排考任务 %s 执行失败", claim.id)
        await _fail(sessions, claim, "生成排考草稿失败，请联系管理员查看日志。")
    return True


async def serve(sessions, *, interval=1.0):
    while True:
        if not await run_once(sessions):
            await asyncio.sleep(interval)
