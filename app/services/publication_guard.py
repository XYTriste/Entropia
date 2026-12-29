"""发布前的只读诊断。完整性检查只解释拒绝原因，不能证明考表可发布。"""

import json
import math
from collections import Counter
from typing import Literal

from pydantic import BaseModel, PositiveInt, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Class,
    Classroom,
    Course,
    CourseClass,
    Exam,
    ScheduleConfig,
    Teacher,
    TimeSlot,
)
from app.models.exam import ExamStatus


def _finite_number(token: str) -> float:
    # Python 默认接受 NaN、Infinity 和浮点溢出，响应编码时才会报错。
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("快照含无效数值")
    return value


def read_snapshot(raw: str | None) -> dict | None:
    """早期版本可能没有快照或含损坏的 JSON，也应能查看和保护版本记录。"""
    if not raw:
        return None
    try:
        data = json.loads(
            raw, parse_constant=_finite_number, parse_float=_finite_number
        )
        return data if isinstance(data, dict) else None
    except (ValueError, RecursionError):
        return None


class _Assignment(BaseModel):
    class_id: PositiveInt
    student_count: PositiveInt


class _Room(BaseModel):
    classroom_id: PositiveInt
    student_count: PositiveInt
    class_assignments: list[_Assignment]


class _Invigilator(BaseModel):
    teacher_id: PositiveInt
    role: Literal["fixed", "patrol"]
    classroom_id: PositiveInt | None


class _Exam(BaseModel):
    course_id: PositiveInt
    exam_label: Literal["A", "B"] | None
    time_slot_id: PositiveInt
    exam_date: str
    slot_code: str
    classrooms: list[_Room]
    teachers: list[_Invigilator]


class _Patrol(BaseModel):
    time_slot_id: PositiveInt
    teacher_ids: list[PositiveInt]


class _Plan(BaseModel):
    exams: list[_Exam]
    patrol_teachers: list[_Patrol]


async def publication_block_reason(db: AsyncSession, raw: str | None) -> str:
    """检查明显缺项。即使各项齐全，仍须等待独立的完整约束校验。"""
    snapshot = read_snapshot(raw)
    if not snapshot:
        return "快照缺失或损坏"
    if not snapshot.get("exams"):
        return "空考表不能覆盖现行考表"
    scope = snapshot.get("scope")
    if not isinstance(scope, dict) or "course_ids" not in scope:
        return "旧快照缺少排考范围，请重新生成全量草稿"
    if scope.get("strategy") != "full" or scope["course_ids"] is not None:
        return "局部排考只能保存为草稿"
    if snapshot.get("success") is not True or snapshot.get("violations") != []:
        return "排考未成功或仍有约束问题"
    try:
        plan = _Plan.model_validate(snapshot, strict=True)
    except ValidationError:
        return "快照中的场次、班级或监考明细缺失或无效"

    courses = dict(
        (
            await db.execute(select(Course.id, Course.needs_ab).where(Course.is_active))
        ).all()
    )
    current = set(
        await db.scalars(
            select(Exam.course_id).where(Exam.status == ExamStatus.SCHEDULED)
        )
    )
    expected = Counter(
        (cid, label)
        for cid, ab in courses.items()
        for label in (("A", "B") if ab else (None,))
    )
    if (
        not current.issubset(courses)
        or Counter((e.course_id, e.exam_label) for e in plan.exams) != expected
    ):
        return "未完整覆盖现行课程、启用课程及其分卷"

    links = await db.execute(
        select(CourseClass.course_id, Class.id, Class.student_count)
        .join(Class, CourseClass.class_id == Class.id)
        .where(CourseClass.course_id.in_(courses))
    )
    roster = {(course, group): count for course, group, count in links}
    capacities = dict(
        (
            await db.execute(
                select(Classroom.id, Classroom.capacity).where(Classroom.is_active)
            )
        ).all()
    )
    slots = {
        sid: (day.isoformat(), code)
        for sid, day, code in await db.execute(
            select(TimeSlot.id, TimeSlot.exam_date, TimeSlot.slot_code).where(
                TimeSlot.exam_date.is_not(None)
            )
        )
    }
    teachers = set(await db.scalars(select(Teacher.id).where(Teacher.is_active)))
    config = await db.scalar(
        select(ScheduleConfig).order_by(ScheduleConfig.id.desc()).limit(1)
    )
    fixed_count = config.fixed_teachers_per_room if config else 2
    patrol_count = config.patrol_teacher_count_per_slot_pair if config else 2
    patrols = {p.time_slot_id: set(p.teacher_ids) for p in plan.patrol_teachers}
    if (
        len(patrols) != len(plan.patrol_teachers)
        or set(patrols) != {e.time_slot_id for e in plan.exams}
        or any(
            len(p.teacher_ids) != patrol_count
            or len(set(p.teacher_ids)) != patrol_count
            for p in plan.patrol_teachers
        )
    ):
        return "各考试时段的巡考记录不完整"

    assigned = Counter()
    for exam in plan.exams:
        if slots.get(exam.time_slot_id) != (exam.exam_date, exam.slot_code):
            return "考试日期或节次与当前时段不一致"
        rooms = {r.classroom_id for r in exam.classrooms}
        if not rooms or len(rooms) != len(exam.classrooms):
            return "考场缺失或重复"
        for room in exam.classrooms:
            if room.student_count > capacities.get(room.classroom_id, 0):
                return "考场已失效或容量不足"
            if room.student_count != sum(
                a.student_count for a in room.class_assignments
            ):
                return "考场人数与班级明细不符"
            for group in room.class_assignments:
                assigned[exam.course_id, group.class_id] += group.student_count

        ids = {t.teacher_id for t in exam.teachers}
        fixed = Counter(t.classroom_id for t in exam.teachers if t.role == "fixed")
        patrol = {t.teacher_id for t in exam.teachers if t.role == "patrol"}
        if (
            not ids.issubset(teachers)
            or len(ids) != len(exam.teachers)
            or fixed != {rid: fixed_count for rid in rooms}
            or patrol != patrols[exam.time_slot_id]
        ):
            return "固定监考或巡考人员已失效、重复或缺额"

    if assigned != roster:
        return "课程对应班级或考生人数与现行资料不一致"
    return "尚无独立的完整约束校验结果"
