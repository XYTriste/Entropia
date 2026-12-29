"""仪表盘按现行投影或指定历史版本计算统计。"""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Classroom, Exam, ExamClassroom, Teacher, TimeSlot
from app.models.exam import ExamStatus
from app.schemas.responses import Result, ScheduleKPI
from app.services.data_guard import lock_schedule_inputs
from app.services.result_data import ResultSource, distinct_duties, read_exams, result_source
from app.services.versioning import version_state

router = APIRouter(tags=["KPI 数据"])


def _percentage(value: int, capacity: int | None):
    if capacity is None:
        return None
    return round(value / capacity * 100, 1) if capacity else 0


async def _projection(db: AsyncSession, period_id: int | None):
    """只统计当前考试，监考教师的工作量已经按实际节次和半天写入现行表。"""
    filters = []
    if period_id is not None:
        filters.append(
            Exam.time_slot_id.in_(select(TimeSlot.id).where(TimeSlot.period_id == period_id))
        )
    counts = dict(
        (
            await db.execute(
                select(Exam.status, func.count(Exam.id)).where(*filters).group_by(Exam.status)
            )
        ).all()
    )
    rooms = (
        await db.execute(
            select(ExamClassroom.classroom_id, ExamClassroom.total_students, Classroom.capacity)
            .join(Exam, Exam.id == ExamClassroom.exam_id)
            .join(Classroom, Classroom.id == ExamClassroom.classroom_id)
            .where(Exam.status == ExamStatus.SCHEDULED, *filters)
        )
    ).all()
    room_count = await db.scalar(select(func.count(Classroom.id)).where(Classroom.is_active))
    assigned, capacity = (
        await db.execute(
            select(
                func.sum(Teacher.current_slots),
                func.sum(Teacher.max_slots).filter(Teacher.is_active),
            )
        )
    ).one()
    scheduled = counts.get(ExamStatus.SCHEDULED, 0)
    # 其他批次不应显示当前批次的全局教师计数。
    if period_id is not None and not scheduled:
        assigned = 0
    return (
        scheduled,
        counts.get(ExamStatus.PENDING, 0),
        rooms,
        room_count,
        assigned or 0,
        capacity or 0,
    )


async def _history(db: AsyncSession, source: ResultSource):
    """历史资源分母仅取本版本冻结的输入。旧版快照缺失分母时返回未知。"""
    exams = await read_exams(db, source, status=None)
    scheduled = [e for e in exams if e["status"] == "scheduled"]
    pending = sum(e["status"] == "pending" for e in exams)
    rooms = [
        (r["classroom_id"], r["total_students"], r["capacity"])
        for e in scheduled
        for r in e["classrooms"]
    ]
    assigned = sum(1 for _ in distinct_duties(scheduled))
    staff = source.inputs.get("teachers")
    classrooms = source.inputs.get("classrooms")
    capacity = None
    if isinstance(staff, list) and all(type(t.get("max_slots")) is int for t in staff):
        capacity = sum(t["max_slots"] for t in staff)
    room_count = len(classrooms) if isinstance(classrooms, list) else None
    return len(scheduled), pending, rooms, room_count, assigned, capacity


@router.get("/", response_model=Result[ScheduleKPI])
async def get_kpi_data(
    db: AsyncSession = Depends(get_db),
    source: ResultSource = Depends(result_source),
):
    """仅对与生效版本完成双向核对的现行考表显示校验通过。"""
    if source.version_id is not None:
        # 指定的快照可能就是当前版本，核对时须避免读到切换中的数据。
        await lock_schedule_inputs(db)
    state = await version_state(db, verify_projection=True)
    verified = (
        state.active_id is not None
        and state.blocked is None
        and source.version_id in (None, state.active_id)
        and source.period_id in (None, state.period_id)
    )
    if source.version_id is not None:
        stats = await _history(db, source)
    else:
        stats = await _projection(db, source.period_id)
    scheduled, pending, rooms, room_count, assigned, capacity = stats
    loads = [n / cap for _, n, cap in rooms if cap and cap > 0]
    return {
        "code": 0,
        "message": "success",
        "data": {
            "scheduled_exams": scheduled,
            "pending_exams": pending,
            "total_exam_sessions": len(rooms),
            "classroom_utilization": _percentage(len({rid for rid, _, _ in rooms}), room_count),
            "assigned_teacher_slots": assigned,
            "teacher_assignment_rate": _percentage(assigned, capacity),
            "conflict_count": 0 if verified else None,
            "validation_status": "passed" if verified else "unverified",
            "student_flow": sum(n for _, n, _ in rooms),
            "avg_classroom_load": round(sum(loads) / len(loads) * 100, 1) if loads else 0,
        },
    }
