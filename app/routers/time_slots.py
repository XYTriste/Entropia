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
from sqlalchemy import select
from sqlalchemy.engine import Row
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.crud import time_slot as time_slot_crud
from app.database import get_db
from app.models.time_slot import TimeSlot
from app.schemas.time_slot import TimeSlotResponse
from app.services.data_guard import guard_no_schedule, lock_schedule_inputs
from app.services.time_slot_templates import TEMPLATE_KEYS

router = APIRouter()

DAY_NAMES = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五"}


@router.get("/", response_model=dict)
async def list_time_slots(
    db: AsyncSession = Depends(get_db),
    day_of_week: int | None = Query(None, ge=1, le=5, description="按星期过滤"),
) -> dict:
    """获取时段列表 (含占用状态)"""
    query = select(TimeSlot).options(
        selectinload(TimeSlot.exams),
        selectinload(TimeSlot.patrol_teachers),
    )

    if day_of_week:
        query = query.where(TimeSlot.day_of_week == day_of_week)

    result = await db.execute(query.order_by(TimeSlot.id))
    items = result.scalars().all()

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
        "data": {"total": len(data_items), "items": data_items},
    }


class TimeSlotGenerateRequest(BaseModel):
    """生成考试时段请求"""

    start_date: date = Field(..., description="考试起始日期 (必须是周一)")
    weeks: int = Field(1, ge=1, le=4, description="考试周数 (1-4)")


def _slot_key(slot: TimeSlot | Row) -> tuple:
    return (
        slot.exam_date,
        slot.day_of_week,
        slot.slot_code,
        slot.start_time,
        slot.end_time,
        slot.is_continuous,
    )


@router.post("/generate", response_model=dict)
async def generate_time_slots(
    req: TimeSlotGenerateRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """首次生成日期时段。完全相同的请求复用原记录，禁止覆盖已有日历。"""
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
    dated = slots.where(TimeSlot.exam_date.is_not(None))
    generated = (await db.execute(dated)).all()
    if generated:
        if [_slot_key(slot) for slot in generated] != [_slot_key(slot) for slot in expected]:
            raise HTTPException(
                status_code=409,
                detail="已有日期时段与请求不一致，不能覆盖。请核对现有日期、周数和模板。",
            )
        action = "复用"
    else:
        await guard_no_schedule(db)
        db.add_all(expected)
        await db.flush()
        generated = (await db.execute(dated)).all()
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
        "data": {"total": len(data_items), "items": data_items},
    }


@router.delete("/{time_slot_id}", response_model=dict)
async def delete_time_slot(
    time_slot_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """删除时段（仅允许删除有 exam_date 的生成记录，模板记录不可删除）"""
    await time_slot_crud.delete(db, id=time_slot_id)
    return {"code": 0, "message": "删除成功"}


@router.get("/overview", response_model=dict)
async def get_time_slot_overview(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取时段总览矩阵 (日期 x 时段)"""
    result = await db.execute(
        select(TimeSlot)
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

    return {"code": 0, "message": "success", "data": {"matrix": matrix}}
