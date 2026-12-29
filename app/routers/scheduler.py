"""排考队列、版本查询、发布、回滚与配置。"""

import json
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.access import Identity, authorize
from app.database import get_db
from app.models import ExamPeriod, ScheduleConfig, ScheduleTask, ScheduleVersion
from app.models.schedule_version import ScheduleVersionStatus
from app.schemas.responses import Result, ScheduleJob, VersionDetail, VersionList, VersionSwitch
from app.schemas.task import ScheduleRunRequest
from app.services.data_guard import lock_schedule_inputs
from app.services.schedule_queue import cancel_job, enqueue, find_job, job_data
from app.services.versioning import get_version, reviewed_detail, switch_version, version_state

router = APIRouter()


@router.post("/run", status_code=202, response_model=Result[ScheduleJob])
async def run_scheduler(req: ScheduleRunRequest, db: AsyncSession = Depends(get_db)):
    """登记排考任务并返回任务号。后台只会生成草稿，发布仍需管理员确认。"""
    task = await enqueue(db, req)
    return {"code": 0, "message": task.stage, "data": await job_data(db, task)}


@router.get("/latest", response_model=Result[ScheduleJob | None])
async def latest_scheduler_job(db: AsyncSession = Depends(get_db)):
    """恢复登录账号自己的任务，优先返回仍在执行或排队的请求。"""
    task = await db.scalar(
        select(ScheduleTask)
        .where(ScheduleTask.operator == db.info["operator"])
        .order_by(ScheduleTask.active_key.is_(None), ScheduleTask.id.desc())
        .limit(1)
        .execution_options(populate_existing=True)
    )
    data = await job_data(db, task, skip_missing=True) if task else None
    return {"code": 0, "message": "success", "data": data}


@router.get("/status/{job_id}", response_model=Result[ScheduleJob])
async def get_scheduler_status(
    job_id: str, db: AsyncSession = Depends(get_db), identity: Identity = Depends(authorize)
):
    task = await find_job(db, job_id, admin=identity.role == "admin")
    return {"code": 0, "message": "success", "data": await job_data(db, task)}


@router.post("/cancel/{job_id}", response_model=Result[ScheduleJob])
async def cancel_scheduler_job(
    job_id: str, db: AsyncSession = Depends(get_db), identity: Identity = Depends(authorize)
):
    """取消自己的任务。管理员可取消其他人的任务，已结束的任务保持原状。"""
    task = await cancel_job(db, job_id, admin=identity.role == "admin")
    return {"code": 0, "message": task.stage, "data": await job_data(db, task)}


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
    await lock_schedule_inputs(db, exclusive=True)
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

    # 配置和审计由请求会话统一提交，避免提前关闭事务后再读取配置。
    await db.flush()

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
