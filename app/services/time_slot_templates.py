"""初始化脚本和 API 共用的周模板规则。带日期时段不参与模板补齐。"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.time_slot import TimeSlot

SLOTS = (
    ("T1", "08:30", "10:10", True),
    ("T2", "10:20", "12:00", False),
    ("T3", "14:00", "15:40", True),
    ("T4", "15:50", "17:30", False),
)
TEMPLATE_KEYS = frozenset((day, code) for day in range(1, 6) for code, *_ in SLOTS)


def template_key_query():
    """周模板和带日期的考试时段可拥有相同星期和节次，按 exam_date 区分。"""
    return select(TimeSlot.day_of_week, TimeSlot.slot_code).where(TimeSlot.exam_date.is_(None))


def init_time_slots_sync(session: Session) -> int:
    """只补缺失模板，原有时段、主键、关联和自定义时间均保留。"""
    existing = session.execute(template_key_query()).all()
    keys = set(existing)
    if len(existing) != len(keys) or not keys.issubset(TEMPLATE_KEYS):
        raise RuntimeError("时段模板重复或不符合周一至周五 T1–T4，需先核对。")
    for day in range(1, 6):
        for code, start, end, continuous in SLOTS:
            if (day, code) not in keys:
                session.add(
                    TimeSlot(
                        day_of_week=day,
                        slot_code=code,
                        start_time=start,
                        end_time=end,
                        is_continuous=continuous,
                    )
                )
    return len(TEMPLATE_KEYS - keys)
