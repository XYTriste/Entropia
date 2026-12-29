"""排考草稿、版本查询、发布、回滚与配置。"""

import json
import logging
import uuid
from datetime import date, datetime
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import ExamPeriod, ScheduleConfig, ScheduleVersion
from app.models.schedule_version import ScheduleVersionStatus
from app.schemas.responses import Result, ScheduleJob, VersionDetail, VersionList, VersionSwitch
from app.services.data_guard import lock_schedule_inputs
from app.services.exam_periods import resolve_period
from app.services.schedule_inputs import read_inputs
from app.services.version_snapshot import make_snapshot
from app.services.versioning import (
    build_version,
    get_version,
    switch_version,
    verify_version,
    version_data,
    version_state,
    reviewed_detail,
)

router = APIRouter()
logger = logging.getLogger(__name__)

# 排考任务内存存储 (生产环境应使用 Redis)
_scheduler_jobs: dict[str, dict[str, Any]] = {}


# ============================================================
# 请求模型
# ============================================================


class ScheduleRunRequest(BaseModel):
    """运行排考引擎请求"""

    period_id: int | None = Field(None, ge=1)
    course_ids: list[int] | None = Field(None, description="指定排考的课程ID列表 (None=全部)")
    strategy: Literal["full", "public_only", "major_only"] = Field(
        "full", description="策略: full / public_only / major_only"
    )
    fixed_teachers_per_room: int | None = Field(
        None, ge=1, le=2, description="每教室固定监考人数 (None=使用数据库配置)"
    )
    enable_max_days_constraint: bool | None = Field(
        None, description="是否启用最大监考天数约束 (None=使用数据库配置)"
    )
    enable_day_continuity_constraint: bool | None = Field(
        None, description="是否启用日期连续性约束 (None=使用数据库配置)"
    )
    max_days: int | None = Field(
        None, ge=1, le=5, description="最大监考天数上限 (None=使用数据库配置或引擎自动计算)"
    )
    exam_start_date: Optional[date] = Field(None, description="考试起始日期 (None=使用数据库配置)")
    exam_weeks: Optional[int] = Field(
        None, ge=1, le=4, description="考试周数 (None=使用数据库配置)"
    )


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


@router.post("/run", response_model=Result[ScheduleJob], response_model_exclude_unset=True)
async def run_scheduler(req: ScheduleRunRequest, db: AsyncSession = Depends(get_db)) -> dict:
    """生成完整版本或局部预览。历史实表不参与自动覆盖。"""
    job_id = str(uuid.uuid4())
    job = _scheduler_jobs[job_id] = {
        "job_id": job_id,
        "status": "running",
        "created_at": datetime.now().isoformat(),
        "result": None,
    }

    def failed(message):
        job.update(status="failed", error=message)
        return {"code": 0, "message": "排考未完成", "data": job}

    try:
        period = await resolve_period(db, req.period_id)
        if not period:
            return failed("请先生成考试批次及带日期的时段")
        inputs = await read_inputs(db, period.id)
        state = await version_state(db, verify_projection=True)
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
        frozen = inputs.freeze(overrides)
        result = inputs.engine(overrides).run(
            courses=checked,
            classrooms=inputs.classrooms,
            teachers=inputs.teachers,
            time_slots=inputs.slots,
            exam_start_date=period.start_date,
            exam_weeks=period.weeks,
            retained_exams=retained,
        )
        # 长时间求解时不占有写锁。保存前在同一事务内确认输入与父版本均未变化。
        await lock_schedule_inputs(db, exclusive=True)
        try:
            current = await read_inputs(db, inputs.period_id)
            unchanged = current.freeze(overrides) == frozen
        except ValueError:
            unchanged = False
        if not unchanged or await version_state(db, verify_projection=True) != state:
            await db.rollback()
            return failed(
                "排考期间基础资料已删除或变更，或现行版本、日历、配置已调整，请重新生成草稿"
            )

        snapshot = make_snapshot(
            inputs,
            frozen,
            result,
            scope={"strategy": req.strategy, "course_ids": req.course_ids},
            kind=kind,
            revision=state.revision,
            parent_id=state.active_id,
            checked_courses=checked,
        )
        version = build_version(
            db,
            snapshot,
            frozen,
            description=f"自动排考草稿（{len(checked)} 门课程）",
            reason="自动排考" if kind != "derived" else "从现行版本局部重排",
        )
        db.add(version)
        await db.flush()
        data = version_data(version, state, include_report=True)
        data.update(
            version_id=version.id,
            exams_scheduled=len(result.exams),
            violations=snapshot["violations"],
            solve_time=f"{result.solve_time:.2f}s",
        )
        await db.commit()
        job.update(
            status="completed" if result.success else "completed_with_violations", result=data
        )
        return {"code": 0, "message": "success", "data": job}
    except HTTPException:
        _scheduler_jobs.pop(job_id, None)
        raise
    except ValueError as exc:
        await db.rollback()
        return failed(str(exc))
    except Exception:
        await db.rollback()
        logger.exception("生成排考草稿失败，任务 %s", job_id)
        return failed("生成排考草稿失败，请联系管理员查看日志")


@router.get(
    "/status/{job_id}", response_model=Result[ScheduleJob], response_model_exclude_unset=True
)
async def get_scheduler_status(job_id: str, db: AsyncSession = Depends(get_db)):
    job = _scheduler_jobs.get(job_id)
    if not job:
        raise HTTPException(404, "排考任务不存在")
    data = job["result"]
    if data:
        v = await db.get(ScheduleVersion, data["version_id"], populate_existing=True)
        if not v or v.version_no != data["version_no"]:
            raise HTTPException(404, "任务对应的草稿已删除")
        state = await version_state(db, verify_projection=True)
        data.update(await reviewed_detail(db, v, state))
    return {"code": 0, "message": "success", "data": job}


class SwitchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    expected_revision: int = Field(ge=0, strict=True)
    reason: str = Field(min_length=1, max_length=255)


async def _switch(db, version_id, req, rollback):
    data = await switch_version(
        db,
        version_id,
        rollback=rollback,
        expected_revision=req.expected_revision if req else None,
        reason=req.reason if req else None,
    )
    return {"code": 0, "message": "版本已生效", "data": data}


@router.post("/apply/{version_id}", response_model=Result[VersionSwitch])
async def apply_schedule_version(
    version_id: int, req: SwitchRequest | None = None, db: AsyncSession = Depends(get_db)
):
    return await _switch(db, version_id, req, False)


@router.post("/rollback/{version_id}", response_model=Result[VersionSwitch])
async def rollback_schedule_version(
    version_id: int, req: SwitchRequest | None = None, db: AsyncSession = Depends(get_db)
):
    return await _switch(db, version_id, req, True)


@router.get("/versions", response_model=Result[VersionList])
async def list_schedule_versions(db: AsyncSession = Depends(get_db), period_id: int | None = None):
    state = await version_state(db, verify_projection=True)
    query = select(ScheduleVersion).order_by(
        ScheduleVersion.created_at.desc(), ScheduleVersion.id.desc()
    )
    if period_id is not None:
        query = query.where(ScheduleVersion.period_id == period_id)
    versions = (await db.scalars(query.execution_options(populate_existing=True))).all()
    inputs_by_period = {}
    return {
        "code": 0,
        "message": "success",
        "data": {
            "total": len(versions),
            "revision": state.revision,
            "active_version_id": state.active_id,
            "items": [
                await reviewed_detail(
                    db, v, state, include_report=False, inputs_by_period=inputs_by_period
                )
                for v in versions
            ],
        },
    }


@router.get("/versions/{version_id}", response_model=Result[VersionDetail])
async def get_schedule_version(version_id: int, db: AsyncSession = Depends(get_db)):
    state = await version_state(db, verify_projection=True)
    v = await get_version(db, version_id)
    return {
        "code": 0,
        "message": "success",
        "data": await reviewed_detail(db, v, state, include_snapshot=True),
    }


@router.delete("/versions/{version_id}", response_model=dict)
async def delete_schedule_version(version_id: int, db: AsyncSession = Depends(get_db)):
    await lock_schedule_inputs(db, exclusive=True)
    version = await get_version(db, version_id, lock=True)
    if version.status != ScheduleVersionStatus.DRAFT:
        raise HTTPException(409, "已发布或归档的排考版本不可删除")
    if await db.scalar(
        select(ScheduleVersion.id).where(ScheduleVersion.parent_version_id == version_id)
    ) or await db.scalar(select(ExamPeriod.id).where(ExamPeriod.active_version_id == version_id)):
        raise HTTPException(409, "已被引用的版本不可删除")
    await db.delete(version)
    await db.flush()
    return {"code": 0, "message": "草稿已删除", "data": {"deleted_exams": 0}}


class ScheduleConfigUpdate(BaseModel):
    """更新排考配置请求"""

    fixed_teachers_per_room: int = Field(2, ge=1, le=2, description="每教室固定监考人数")
    patrol_teacher_count_per_slot_pair: int = Field(
        2, ge=1, le=5, description="每时段对流动监考人数"
    )
    patrol_group_rules: list[dict] = Field(default_factory=list, description="流动监考分组规则")
    classroom_priority_rules: list[dict] = Field(default_factory=list, description="教室优先级规则")
    enable_max_days_constraint: bool = Field(True, description="是否启用最大监考天数约束")
    enable_day_continuity_constraint: bool = Field(True, description="是否启用日期连续性约束")
    max_days: int = Field(3, ge=1, le=5, description="最大监考天数上限")
    exam_start_date: Optional[date] = Field(None, description="考试起始日期")
    exam_weeks: int = Field(1, ge=1, le=4, description="考试周数")
    ab_major_preference: bool = Field(False, description="AB卷同专业集中偏好")
    ab_major_tolerance: float = Field(
        0.15, ge=0.0, le=1.0, description="AB卷同专业集中人数均衡容忍度"
    )


@router.get("/config", response_model=dict)
async def get_schedule_config(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取排考配置"""
    result = await db.execute(select(ScheduleConfig).order_by(ScheduleConfig.id.desc()).limit(1))
    config = result.scalar_one_or_none()
    if not config:
        return {
            "code": 0,
            "message": "success",
            "data": {
                "fixed_teachers_per_room": 2,
                "patrol_teacher_count_per_slot_pair": 2,
                "patrol_group_rules": [
                    {"group_name": "流动监考5-2和理东二", "patterns": ["5-2*", "理东二"]},
                    {"group_name": "流动监考5-3", "patterns": ["5-3*"]},
                ],
                "classroom_priority_rules": [
                    {"priority": 1, "patterns": ["5-2*"]},
                    {"priority": 2, "patterns": ["5-3*"]},
                ],
                "enable_max_days_constraint": True,
                "enable_day_continuity_constraint": True,
                "max_days": 3,
                "exam_start_date": None,
                "exam_weeks": 1,
                "ab_major_preference": False,
                "ab_major_tolerance": 0.15,
            },
        }
    import json

    return {
        "code": 0,
        "message": "success",
        "data": {
            "fixed_teachers_per_room": config.fixed_teachers_per_room,
            "patrol_teacher_count_per_slot_pair": config.patrol_teacher_count_per_slot_pair,
            "patrol_group_rules": (
                json.loads(config.patrol_group_rules) if config.patrol_group_rules else []
            ),
            "classroom_priority_rules": (
                json.loads(config.classroom_priority_rules)
                if config.classroom_priority_rules
                else []
            ),
            "enable_max_days_constraint": config.enable_max_days_constraint,
            "enable_day_continuity_constraint": config.enable_day_continuity_constraint,
            "max_days": config.max_days,
            "exam_start_date": (
                config.exam_start_date.isoformat() if config.exam_start_date else None
            ),
            "exam_weeks": config.exam_weeks,
            "ab_major_preference": config.ab_major_preference,
            "ab_major_tolerance": config.ab_major_tolerance,
        },
    }


@router.put("/config", response_model=dict)
async def update_schedule_config(
    req: ScheduleConfigUpdate,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """更新排考配置"""
    await lock_schedule_inputs(db)
    result = await db.execute(select(ScheduleConfig).order_by(ScheduleConfig.id.desc()).limit(1))
    config = result.scalar_one_or_none()
    if not config:
        config = ScheduleConfig()
        db.add(config)

    config.fixed_teachers_per_room = req.fixed_teachers_per_room
    config.patrol_teacher_count_per_slot_pair = req.patrol_teacher_count_per_slot_pair
    config.patrol_group_rules = json.dumps(req.patrol_group_rules, ensure_ascii=False)
    config.classroom_priority_rules = json.dumps(req.classroom_priority_rules, ensure_ascii=False)
    config.enable_max_days_constraint = req.enable_max_days_constraint
    config.enable_day_continuity_constraint = req.enable_day_continuity_constraint
    config.max_days = req.max_days
    config.exam_start_date = req.exam_start_date
    config.exam_weeks = req.exam_weeks
    config.ab_major_preference = req.ab_major_preference
    config.ab_major_tolerance = req.ab_major_tolerance

    await db.commit()
    await db.refresh(config)

    return {
        "code": 0,
        "message": "配置已更新",
        "data": {
            "fixed_teachers_per_room": config.fixed_teachers_per_room,
            "patrol_teacher_count_per_slot_pair": config.patrol_teacher_count_per_slot_pair,
            "patrol_group_rules": req.patrol_group_rules,
            "classroom_priority_rules": req.classroom_priority_rules,
            "enable_max_days_constraint": config.enable_max_days_constraint,
            "enable_day_continuity_constraint": config.enable_day_continuity_constraint,
            "max_days": config.max_days,
            "exam_start_date": (
                config.exam_start_date.isoformat() if config.exam_start_date else None
            ),
            "exam_weeks": config.exam_weeks,
            "ab_major_preference": config.ab_major_preference,
            "ab_major_tolerance": config.ab_major_tolerance,
        },
    }
