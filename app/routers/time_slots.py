"""
考试排考系统 - 时段管理路由

提供时段的查询操作以及总览矩阵:
- 列表 (含占用状态)
- 时段总览矩阵
- 根据起始日期生成多周时段
"""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, or_, select
from sqlalchemy.engine import Row
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.access import Identity, authorize
from app.crud import time_slot as time_slot_crud
from app.crud.pagination import read_page
from app.database import get_db
from app.models.exam import Exam
from app.models.patrol_teacher import PatrolTeacher
from app.models.exam_period import ExamPeriod
from app.models.time_slot import TimeSlot
from app.schemas.time_slot import TimeSlotResponse
from app.schemas.responses import DatedSlot, PeriodList, Result, SlotList, SlotUsage
from app.services.data_guard import guard_no_schedule, lock_schedule_inputs
from app.services.exam_periods import resolve_period
from app.services.time_slot_templates import TEMPLATE_KEYS

router = APIRouter()

DAY_NAMES = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五"}


@router.get("/periods", response_model=Result[PeriodList])
async def list_periods(db: AsyncSession = Depends(get_db)) -> dict:
    """按日期列出所有考试批次，包括尚无生效版本的批次。"""
    periods = await db.scalars(select(ExamPeriod).order_by(ExamPeriod.start_date, ExamPeriod.id))
    items = [
        {
            "id": period.id,
            "start_date": period.start_date,
            "weeks": period.weeks,
            "active_version_id": period.active_version_id,
            "revision": period.revision,
        }
        for period in periods
    ]
    return {"code": 0, "message": "success", "data": {"total": len(items), "items": items}}


def _in_period(period: ExamPeriod | None):
    # 尚无批次时保留旧日历的只读视图，已有批次则只附带周模板。
    if period is None:
        return TimeSlot.period_id.is_(None)
    template = TimeSlot.exam_date.is_(None) & TimeSlot.period_id.is_(None)
    return or_(template, TimeSlot.period_id == period.id)


@router.get("/", response_model=Result[SlotList[SlotUsage]])
async def list_time_slots(
    db: AsyncSession = Depends(get_db),
    day_of_week: int | None = Query(None, ge=1, le=5, description="按星期过滤"),
    period_id: int | None = Query(None, description="考试批次"),
    skip: int = Query(0, ge=0),
    limit: int | None = Query(None, ge=1, le=10000, description="省略时不限制条数"),
    search: str | None = Query(None, description="按日期、星期、节次或时间搜索"),
    templates_only: bool = Query(False, description="仅查询无日期周模板"),
) -> dict:
    """获取时段列表 (含占用状态)，兼容原有按批次取完整日历的请求。"""
    if templates_only and period_id is not None:
        raise HTTPException(422, "仅查周模板时无需指定考试批次。")
    period = None if templates_only else await resolve_period(db, period_id)
    query = (
        select(TimeSlot)
        .where(_in_period(period))
        .options(
            selectinload(TimeSlot.exams).load_only(Exam.id),
            selectinload(TimeSlot.patrol_teachers).load_only(PatrolTeacher.id),
        )
    )

    if day_of_week:
        query = query.where(TimeSlot.day_of_week == day_of_week)

    if templates_only:
        query = query.where(TimeSlot.exam_date.is_(None))
    if search:
        term = f"%{search}%"
        days = [day for day, name in DAY_NAMES.items() if search in name]
        query = query.where(
            or_(
                cast(TimeSlot.exam_date, String).ilike(term),
                TimeSlot.day_of_week.in_(days),
                TimeSlot.slot_code.ilike(term),
                TimeSlot.start_time.ilike(term),
                TimeSlot.end_time.ilike(term),
                TimeSlot.exam_date.is_(None) if search in "模板" else False,
            )
        )

    total, _, items = await read_page(db, query, TimeSlot.id, skip, limit, False)

    data_items = []
    for ts in items:
        item = TimeSlotResponse.model_validate(ts).model_dump()
        item["day_name"] = DAY_NAMES.get(ts.day_of_week, "")
        item["exam_count"] = len(ts.exams) if ts.exams else 0
        item["patrol_count"] = len(ts.patrol_teachers) if ts.patrol_teachers else 0
        item["is_fully_occupied"] = len(ts.exams) > 0 if ts.exams else False
        if ts.exam_date:
            item["date_label"] = ts.exam_date.strftime("%m-%d")
        data_items.append(item)

    return {
        "code": 0,
        "message": "success",
        "data": {
            "period_id": period.id if period else None,
            "total": total,
            "items": data_items,
        },
    }


class TimeSlotGenerateRequest(BaseModel):
    """生成考试时段请求"""

    start_date: date = Field(..., description="考试起始日期 (必须是周一)")
    weeks: int = Field(1, ge=1, le=4, description="考试周数 (1-4)")
    new_period: bool = Field(False, description="管理员显式另建日期不重叠的批次")


def _slot_key(slot: TimeSlot | Row) -> tuple:
    return (
        slot.exam_date,
        slot.day_of_week,
        slot.slot_code,
        slot.start_time,
        slot.end_time,
        slot.is_continuous,
    )


@router.post("/generate", response_model=Result[SlotList[DatedSlot]])
async def generate_time_slots(
    req: TimeSlotGenerateRequest,
    db: AsyncSession = Depends(get_db),
    actor: Identity = Depends(authorize),
) -> dict:
    """复用完全一致的日历。管理员可显式另建批次，不能覆盖已有日历。"""
    if req.new_period and actor.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可以另建考试批次。")
    if req.start_date.weekday() != 0:
        raise HTTPException(status_code=400, detail="考试起始日期必须是周一")
    if req.start_date > date.max - timedelta(weeks=req.weeks - 1, days=4):
        raise HTTPException(status_code=400, detail="考试结束日期超出有效范围")

    await lock_schedule_inputs(db, exclusive=True)
    # 直接读列，不连带加载全部考场或教师。首次和复用均按数据库记录返回。
    slots = select(TimeSlot.__table__).order_by(
        TimeSlot.exam_date, TimeSlot.day_of_week, TimeSlot.slot_code
    )
    templates = (await db.execute(slots.where(TimeSlot.exam_date.is_(None)))).all()
    if (
        len(templates) != len(TEMPLATE_KEYS)
        or any(slot.period_id is not None for slot in templates)
        or {(slot.day_of_week, slot.slot_code) for slot in templates} != TEMPLATE_KEYS
    ):
        raise HTTPException(status_code=409, detail="需要周一至周五各 T1–T4 共 20 条唯一时段模板。")

    expected = [
        TimeSlot(
            exam_date=req.start_date + timedelta(weeks=week, days=template.day_of_week - 1),
            day_of_week=template.day_of_week,
            slot_code=template.slot_code,
            start_time=template.start_time,
            end_time=template.end_time,
            is_continuous=template.is_continuous,
        )
        for week in range(req.weeks)
        for template in templates
    ]
    periods = (await db.scalars(select(ExamPeriod))).all()
    period = next((p for p in periods if p.start_date == req.start_date), None)
    if period is not None:
        generated = (await db.execute(slots.where(TimeSlot.period_id == period.id))).all()
        if period.weeks != req.weeks or [_slot_key(s) for s in generated] != [
            _slot_key(s) for s in expected
        ]:
            raise HTTPException(
                status_code=409,
                detail="已有日期时段与请求不一致，不能覆盖。请核对现有日期、周数和模板。",
            )
        action = "复用"
    else:
        dated = select(TimeSlot.id).where(TimeSlot.exam_date.is_not(None))
        if not req.new_period:
            if periods or await db.scalar(select(dated.exists())):
                raise HTTPException(
                    status_code=409, detail="已有日期时段，不能覆盖。请管理员另建批次。"
                )
            await guard_no_schedule(db)
        else:
            last_day = req.start_date + timedelta(weeks=req.weeks - 1, days=4)
            overlap = dated.where(TimeSlot.exam_date.between(req.start_date, last_day))
            if any(
                p.start_date <= last_day and (req.start_date - p.start_date).days < p.weeks * 7
                for p in periods
            ) or await db.scalar(select(overlap.exists())):
                raise HTTPException(status_code=409, detail="新批次与已有考试日期重叠，不能生成。")
        period = ExamPeriod(start_date=req.start_date, weeks=req.weeks)
        db.add(period)
        await db.flush()
        for slot in expected:
            slot.period_id = period.id
        db.add_all(expected)
        await db.flush()
        generated = (await db.execute(slots.where(TimeSlot.period_id == period.id))).all()
        action = "生成"

    data_items = []
    for ts in generated:
        item = TimeSlotResponse.model_validate(ts).model_dump()
        item["day_name"] = DAY_NAMES.get(ts.day_of_week, "")
        item["date_label"] = ts.exam_date.strftime("%m-%d") if ts.exam_date else None
        data_items.append(item)

    return {
        "code": 0,
        "message": f"成功{action} {len(data_items)} 个考试时段（{req.weeks} 周）",
        "data": {"period_id": period.id, "total": len(data_items), "items": data_items},
    }


@router.delete("/{time_slot_id}", response_model=dict)
async def delete_time_slot(
    time_slot_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """时段不可单删，保留旧接口并返回受保护原因。"""
    await time_slot_crud.delete(db, id=time_slot_id)
    return {"code": 0, "message": "删除成功"}


@router.get("/overview", response_model=dict)
async def get_time_slot_overview(
    db: AsyncSession = Depends(get_db),
    period_id: int | None = Query(None, description="考试批次"),
) -> dict:
    """获取时段总览矩阵 (日期 x 时段)"""
    period = await resolve_period(db, period_id)
    result = await db.execute(
        select(TimeSlot)
        .where(_in_period(period))
        .options(selectinload(TimeSlot.exams))
        .order_by(TimeSlot.exam_date, TimeSlot.day_of_week, TimeSlot.slot_code)
    )
    all_slots = result.scalars().all()

    # 构建矩阵: 按具体日期分组，每个日期下 4 个时段
    matrix: dict[str, dict[str, dict | None]] = {}
    for slot in all_slots:
        if slot.exam_date is None:
            continue  # 跳过模板记录
        date_key = slot.exam_date.isoformat()
        if date_key not in matrix:
            matrix[date_key] = {}
        exam_count = len(slot.exams) if slot.exams else 0
        matrix[date_key][slot.slot_code] = {
            "time_slot_id": slot.id,
            "time_range": f"{slot.start_time}-{slot.end_time}",
            "exam_count": exam_count,
            "is_occupied": exam_count > 0,
            "is_continuous": slot.is_continuous,
            "day_of_week": slot.day_of_week,
            "day_name": DAY_NAMES.get(slot.day_of_week, ""),
            "date_label": slot.exam_date.strftime("%m-%d"),
        }

    return {
        "code": 0,
        "message": "success",
        "data": {"period_id": period.id if period else None, "matrix": matrix},
    }
