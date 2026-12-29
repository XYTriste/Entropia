"""按考试批次读取排考输入，固定有效规则与匿名化的班级成员指纹。"""

import hashlib
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import noload, selectinload

from app.engine import models as em
from app.engine.scheduler import SchedulingEngine
from app.models import Classroom, Course, CourseClass, ScheduleConfig, Student, Teacher, TimeSlot
from app.models.exam_period import ExamPeriod


def canonical(data) -> str:
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    )


def fingerprint(data) -> str:
    return hashlib.sha256(canonical(data).encode()).hexdigest()


@dataclass
class Inputs:
    period_id: int
    courses: list[em.Course]
    classrooms: list[em.Classroom]
    teachers: list[em.Teacher]
    slots: list[em.TimeSlot]
    config: dict
    calendar: dict

    def engine(self, overrides: dict) -> SchedulingEngine:
        return SchedulingEngine(**{**self.config, **overrides})

    def freeze(self, overrides: dict) -> dict:
        """完整决策输入保存在版本私有字段。成员 ID 只用于复查，不保存个人名单。"""
        data = asdict(self)
        for c in data["courses"]:
            for link in c["class_links"]:
                group = link["class_"]
                group["members_digest"] = fingerprint(group.pop("student_ids"))
        data["overrides"] = overrides
        data["engine_version"] = "constraints-v4"
        return data

    def rules(self, overrides: dict) -> dict:
        engine = self.engine(overrides)
        return dict(
            fixed_teachers_per_room=engine.fixed_teachers_per_room,
            patrol_teacher_count=engine.patrol_teacher_count,
            max_days=engine.effective_max_days(self.slots),
        )


def _settings(config) -> dict:
    return {
        "fixed_teachers_per_room": config.fixed_teachers_per_room if config else 2,
        "patrol_teacher_count": config.patrol_teacher_count_per_slot_pair if config else 2,
        "patrol_group_rules": json.loads(config.patrol_group_rules or "[]") if config else [],
        "classroom_priority_rules": (
            json.loads(config.classroom_priority_rules or "[]") if config else []
        ),
        "enable_max_days_constraint": config.enable_max_days_constraint if config else True,
        "enable_day_continuity_constraint": (
            config.enable_day_continuity_constraint if config else True
        ),
        "max_days": config.max_days if config else None,
        "ab_major_preference": config.ab_major_preference if config else False,
        "ab_major_tolerance": config.ab_major_tolerance if config else 0.15,
    }


async def read_inputs(db: AsyncSession, period_id: int) -> Inputs:
    period = await db.get(ExamPeriod, period_id, populate_existing=True)
    if not period:
        raise ValueError("考试批次不存在")
    slots = (
        await db.execute(
            select(TimeSlot.__table__)
            .where((TimeSlot.period_id == period_id) | TimeSlot.exam_date.is_(None))
            .order_by(TimeSlot.exam_date, TimeSlot.slot_code, TimeSlot.id)
        )
    ).all()
    dated = [s for s in slots if s.exam_date and s.period_id == period_id]
    expected = {
        (period.start_date + timedelta(weeks=w, days=d), d + 1, f"T{n}")
        for w in range(period.weeks)
        for d in range(5)
        for n in range(1, 5)
    }
    if (
        period.start_date.weekday() != 0
        or not 1 <= period.weeks <= 4
        or len(dated) != len(expected)
        or {(s.exam_date, s.day_of_week, s.slot_code) for s in dated} != expected
    ):
        raise ValueError("考试日历有缺失、重复或错位的时段")
    templates = {s.id: s for s in slots if not s.exam_date}
    first_week = {(s.day_of_week, s.slot_code): s.id for s in dated[:20]}

    # 明确刷新关联，防止同一会话中已载入的班级关系覆盖刚录入的内容。
    courses = (
        await db.scalars(
            select(Course)
            .where(Course.is_active.is_(True))
            .order_by(Course.id)
            .options(noload("*"), selectinload(Course.class_links).selectinload(CourseClass.class_))
            .execution_options(populate_existing=True)
        )
    ).all()
    class_ids = {link.class_id for c in courses for link in c.class_links}
    members = defaultdict(list)
    for group_id, sid in await db.execute(
        select(Student.class_id, Student.id)
        .where(Student.class_id.in_(class_ids))
        .order_by(Student.id)
    ):
        members[group_id].append(sid)
    engine_courses = []
    for c in courses:
        assigned = c.dept_assigned_time_slot_id or 0
        if assigned in templates:
            template = templates[assigned]
            assigned = first_week.get((template.day_of_week, template.slot_code), 0)
        ec = em.Course(
            c.id, c.name, c.course_type.value, c.needs_ab, c.dept_assigned_date or 0, assigned
        )
        for link in sorted(c.class_links, key=lambda row: row.id):
            g = link.class_
            if not g:
                raise ValueError("课程关联班级缺失")
            ec.class_links.append(
                em.CourseClass(
                    c.id,
                    g.id,
                    link.grade,
                    em.Class(
                        g.id, g.name, g.student_count, g.grade, g.major_id, tuple(members[g.id])
                    ),
                )
            )
        engine_courses.append(ec)

    rooms = await db.execute(
        select(Classroom.__table__).where(Classroom.is_active).order_by(Classroom.id)
    )
    teachers = await db.execute(
        select(Teacher.__table__).where(Teacher.is_active).order_by(Teacher.id)
    )
    config = await db.scalar(
        select(ScheduleConfig)
        .order_by(ScheduleConfig.id.desc())
        .limit(1)
        .execution_options(populate_existing=True)
    )
    return Inputs(
        period_id,
        engine_courses,
        [
            em.Classroom(r.id, r.name, r.capacity, r.room_type.value, r.is_active, r.floor)
            for r in rooms
        ],
        [em.Teacher(t.id, t.name, t.teacher_type.value, t.max_slots) for t in teachers],
        [
            em.TimeSlot(
                s.id,
                s.day_of_week,
                s.slot_code,
                s.start_time,
                s.end_time,
                s.is_continuous,
                s.exam_date.isoformat(),
            )
            for s in dated
        ],
        _settings(config),
        {
            "start_date": period.start_date.isoformat(),
            "weeks": period.weeks,
            "templates": [
                [s.id, s.day_of_week, s.slot_code, s.start_time, s.end_time, s.is_continuous]
                for s in templates.values()
            ],
            "course_slots": [[c.id, c.dept_assigned_time_slot_id] for c in courses],
        },
    )
