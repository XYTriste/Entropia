"""查询指定批次，未指定时优先选择已有生效版本的最早批次。"""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exam_period import ExamPeriod


async def resolve_period(db: AsyncSession, period_id: int | None = None) -> ExamPeriod | None:
    """只读解析批次。显式传入的编号不存在时，不能静默切到其他批次。"""
    if period_id is not None:
        period = await db.get(ExamPeriod, period_id) if 1 <= period_id <= 2_147_483_647 else None
        if period is None:
            raise HTTPException(status_code=404, detail="考试批次不存在。")
        return period
    return await db.scalar(
        select(ExamPeriod)
        .order_by(ExamPeriod.active_version_id.is_(None), ExamPeriod.start_date, ExamPeriod.id)
        .limit(1)
    )
