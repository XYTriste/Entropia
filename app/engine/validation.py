"""独立核验最终原始考表。只读引擎输入，不使用求解期间的计数、冲突索引或合并展示结果。"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import date
from itertools import pairwise
from typing import Any

from app.engine.models import Class, Classroom, Course, Exam, PatrolResult, Teacher, TimeSlot


@dataclass(frozen=True)
class ValidationIssue:
    """规则编号、受影响对象、实测值和应满足的条件。"""

    code: str
    message: str
    objects: dict[str, Any]
    actual: Any
    required: Any
    severity: str = "error"

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class ValidationReport:
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)

    def as_dict(self) -> dict:
        return {"valid": self.valid, "issues": [issue.as_dict() for issue in self.issues]}

    def error(self, code: str, message: str, actual, required, **objects) -> None:
        self.issues.append(ValidationIssue(code, message, objects, actual, required))


# 编号 HC-01 至 HC-08 沿用 constraints.py。排满策略 HC-09 不参与安全判定。
_CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
_PAIRS = {"T1": "T2", "T3": "T4"}


def _day(slot: TimeSlot) -> str:
    return slot.exam_date if slot.exam_date is not None else f"周{slot.day_of_week}"


def _period(slot: TimeSlot) -> tuple[str, str]:
    return _day(slot), "上午" if slot.slot_code in ("T1", "T2") else "下午"


def _check_calendar(slots, report):
    """以日期和节次确定先后，兼容旧版无日期的单周模板。"""
    days = defaultdict(list)
    dated_count = sum(slot.exam_date is not None for slot in slots)
    if 0 < dated_count < len(slots):
        report.error(
            "HC-20",
            "考试日历混用了周模板和具体日期",
            dated_count,
            len(slots),
            entity="有日期的时段",
        )
    for slot in slots:
        location = {"time_slot_id": slot.id}
        if slot.exam_date is not None:
            try:
                day = date.fromisoformat(slot.exam_date)
                if day.isoformat() != slot.exam_date or day.isoweekday() != slot.day_of_week:
                    raise ValueError
            except (TypeError, ValueError):
                report.error(
                    "HC-20",
                    "考试日期无效或与星期不符",
                    slot.exam_date,
                    f"周{slot.day_of_week} 的 ISO 日期",
                    **location,
                )
        if slot.day_of_week not in range(1, 6) or slot.slot_code not in ("T1", "T2", "T3", "T4"):
            report.error(
                "HC-20",
                "节次不在考试日历内",
                [slot.day_of_week, slot.slot_code],
                "周一至周五 T1 至 T4",
                **location,
            )
            continue
        times = [slot.start_time, slot.end_time]
        if (
            not all(isinstance(t, str) and _CLOCK.fullmatch(t) for t in times)
            or slot.start_time >= slot.end_time
        ):
            report.error("HC-20", "考试起止时间不合法", times, "HH:MM，开始早于结束", **location)
            continue
        days[_day(slot)].append(slot)

    for day, slots_on_day in days.items():
        for first, second in pairwise(sorted(slots_on_day, key=lambda s: s.slot_code)):
            if first.slot_code == second.slot_code or first.end_time > second.start_time:
                report.error(
                    "HC-20",
                    f"{day} 的考试节次重复、倒序或重叠",
                    [first.slot_code, first.end_time, second.slot_code, second.start_time],
                    "节次唯一，前一节结束后才能开始下一节",
                    time_slot_ids=[first.id, second.id],
                )


def _check_courses(courses, exams, slots, report):
    """仅以输入时段和课程为准核对卷别及时间安排。"""
    by_course = defaultdict(list)
    course_types = defaultdict(set)
    dated = any(s.exam_date is not None for s in slots.values())
    for exam in exams:
        refs = {"course_id": exam.course_id, "exam_id": exam.id}
        if (exam.course is not None and exam.course.id != exam.course_id) or (
            exam.time_slot is not None and exam.time_slot.id != exam.time_slot_id
        ):
            report.error(
                "HC-10",
                "考试关联对象与编号不符",
                [
                    exam.course.id if exam.course else None,
                    exam.time_slot.id if exam.time_slot else None,
                ],
                [exam.course_id, exam.time_slot_id],
                **refs,
            )
        if exam.status != "scheduled":
            report.error("HC-11", "考试未完成排考", exam.status, "scheduled", **refs)
        if exam.course_id not in courses:
            report.error("HC-10", "考表包含范围外课程", exam.course_id, "本次输入课程", **refs)
            continue
        by_course[exam.course_id].append(exam)
        slot = slots.get(exam.time_slot_id)
        if not slot or (dated and slot.exam_date is None):
            report.error(
                "HC-20",
                "考试引用未知时段或未落到具体日期",
                exam.time_slot_id,
                "可用考试时段",
                **refs,
            )
            continue
        course_types[_day(slot), slot.slot_code].add(courses[exam.course_id].course_type)
    for (day, code), kinds in course_types.items():
        if "public" in kinds and "major" in kinds:
            report.error(
                "HC-08",
                "专业课占用公共课时段",
                sorted(kinds),
                "专业课使用空闲时段",
                day=day,
                slot_code=code,
            )

    for cid, course in courses.items():
        sessions = by_course[cid]
        expected = ["A", "B"] if course.needs_ab else [None]
        labels = [e.exam_label for e in sessions]
        if Counter(labels) != Counter(expected):
            report.error("HC-11", "课程漏排、重复排考或卷别不符", labels, expected, course_id=cid)
            continue
        parts = {e.exam_label: slots.get(e.time_slot_id) for e in sessions}
        first = parts[expected[0]]
        if first and course.course_type == "public":
            if first.id != course.dept_assigned_time_slot_id or (
                course.dept_assigned_date and first.day_of_week != course.dept_assigned_date
            ):
                report.error(
                    "HC-02",
                    "公共课未按教务指定时段开始",
                    [first.id, first.day_of_week],
                    [course.dept_assigned_time_slot_id, course.dept_assigned_date],
                    course_id=cid,
                )
        if course.needs_ab and first and parts["B"]:
            second = parts["B"]
            if _day(first) != _day(second):
                report.error(
                    "HC-01",
                    "同一课程的两卷必须在同一天完成",
                    [_day(first), _day(second)],
                    "同一天",
                    course_id=cid,
                )
            if _PAIRS.get(first.slot_code) != second.slot_code or not first.is_continuous:
                report.error(
                    "HC-19",
                    "AB 卷未按合法节次连续安排",
                    [first.slot_code, second.slot_code],
                    "A、B 依次使用 T1/T2 或 T3/T4",
                    course_id=cid,
                )


def _check_roster(courses, report) -> dict[tuple[int, int], Class]:
    """以原始课程关联为准生成应考人数表，不能由已排出的考试反推。"""
    roster = {}
    records = {}
    for course in courses.values():
        cid = course.id
        if course.course_type not in {"public", "major"}:
            report.error(
                "HC-10", "课程类别无效", course.course_type, ["public", "major"], course_id=cid
            )
        if not course.class_links:
            report.error("HC-12", "课程没有应考班级", 0, "至少一个班级", course_id=cid)
        registered = set()
        for link in course.class_links:
            group = link.class_
            ref = {"course_id": cid, "class_id": link.class_id}
            if (
                not group
                or link.course_id != cid
                or link.class_id != group.id
                or (cid, link.class_id) in roster
            ):
                report.error(
                    "HC-10",
                    "课程与班级关联重复或引用错误",
                    [link.course_id, link.class_id],
                    "每个班级唯一有效关联",
                    **ref,
                )
                continue
            roster[cid, group.id] = group
            record = [group.name, group.grade, group.major_id, group.student_count]
            original = records.setdefault(group.id, record)
            if original != record:
                report.error("HC-10", "同一班级的基础资料不一致", record, original, **ref)
            if link.grade != group.grade:
                report.error("HC-10", "课程关联班级年级不一致", link.grade, group.grade, **ref)
            if group.student_count <= 0 or len(group.student_ids) > group.student_count:
                report.error(
                    "HC-12",
                    "班级人数无效或少于已知学生数",
                    group.student_count,
                    max(1, len(group.student_ids)),
                    **ref,
                )
            for student in group.student_ids:
                if student in registered:
                    report.error("HC-14", "同一学生被重复计入课程", 2, 1, student_id=student, **ref)
                registered.add(student)

    return roster


def _check_rooms(exams, rooms, slots, roster, report):
    assigned = Counter()
    class_rooms = defaultdict(set)
    labels = defaultdict(set)
    occupied = defaultdict(list)
    for exam in exams:
        ref = {"course_id": exam.course_id, "exam_id": exam.id}
        slot = slots.get(exam.time_slot_id)
        present = set()
        if not exam.classroom_assignments:
            report.error("HC-12", "考试没有考场或没有考生", 0, "至少一个非空考场", **ref)
        for allocation in exam.classroom_assignments:
            rid = allocation.classroom_id
            location = {**ref, "classroom_id": rid}
            room = rooms.get(rid)
            if allocation.exam_id != exam.id or not room or not room.is_active:
                report.error(
                    "HC-10",
                    "考场已停用、不存在或考试引用错误",
                    [allocation.exam_id, rid],
                    "本场考试的可用教室",
                    **location,
                )
            if slot:
                occupied[_day(slot), slot.slot_code, "classroom_id", rid].append(exam.id)
            groups = allocation.class_assignments
            ids = {g.class_id for g in groups}
            if not ids or len(groups) != len(ids):
                report.error(
                    "HC-12",
                    "考场分班为空或重复",
                    [g.class_id for g in groups],
                    "非空且每班一条明细",
                    **location,
                )
            if len(ids) > 2:
                report.error("HC-03", "单个考场混班数超限", len(ids), 2, **location)
            actual = sum(g.student_count for g in groups)
            if allocation.total_students != actual:
                report.error(
                    "HC-12",
                    "考场登记人数与分班人数不符",
                    allocation.total_students,
                    actual,
                    **location,
                )
            if room and max(actual, allocation.total_students) > room.capacity:
                report.error(
                    "HC-04",
                    "考场人数超过教室容量",
                    max(actual, allocation.total_students),
                    room.capacity,
                    **location,
                )
            for group in groups:
                key = (exam.course_id, group.class_id)
                if key not in roster or group.student_count <= 0:
                    report.error(
                        "HC-12",
                        "分班明细含未报名班级或非正人数",
                        group.student_count,
                        "应考班级且人数为正",
                        class_id=group.class_id,
                        **location,
                    )
                    continue
                assigned[key] += group.student_count
                class_rooms[key].add(rid)
                labels[key].add(exam.exam_label)
                present.add(group.class_id)

        # 一班在同一场可拆到几个教室，查重时只登记一次。
        if slot:
            for gid in sorted(present):
                occupied[_day(slot), slot.slot_code, "class_id", gid].append(exam.id)
                for student in set(roster[exam.course_id, gid].student_ids):
                    occupied[_day(slot), slot.slot_code, "student_id", student].append(exam.id)

    for key, group in roster.items():
        refs = {"course_id": key[0], "class_id": key[1]}
        if assigned[key] != group.student_count:
            report.error(
                "HC-12", "班级漏排或重复分配考生", assigned[key], group.student_count, **refs
            )
        if len(class_rooms[key]) > 3:
            report.error(
                "HC-21",
                "同一课程的班级拆分超过三个考场",
                len(class_rooms[key]),
                3,
                classroom_ids=sorted(class_rooms[key]),
                **refs,
            )
        if len(labels[key]) > 1:
            report.error(
                "HC-07",
                "同一班级分到了不同试卷",
                sorted(labels[key], key=str),
                "整班只参加一种卷别",
                **refs,
            )

    constraints = {
        "class_id": ("HC-13", "班级"),
        "student_id": ("HC-14", "学生"),
        "classroom_id": ("HC-15", "教室"),
    }
    for (day, code, kind, resource), exam_ids in occupied.items():
        if len(exam_ids) > 1:
            rule, noun = constraints[kind]
            report.error(
                rule,
                f"{noun} {resource} 在 {day} {code} 重复安排",
                len(exam_ids),
                1,
                day=day,
                slot_code=code,
                exam_ids=exam_ids,
                **{kind: resource},
            )


def _check_patrol(exams, teachers, slots, patrols, patrol_count, report):
    """每节都有巡考记录，同一半天各节的巡考人员应一致。"""
    scheduled = {e.time_slot_id for e in exams if e.time_slot_id in slots}
    patrol_by_slot = {}
    patrol_by_period = {}
    for entry in patrols:
        sid = entry.time_slot_id
        slot = slots.get(sid)
        if not slot or sid not in scheduled or sid in patrol_by_slot:
            report.error(
                "HC-06",
                "巡考时段多余、无效或重复",
                sid,
                "每个考试时段恰有一条记录",
                time_slot_id=sid,
            )
            continue
        if (entry.day_of_week, entry.slot_code) != (slot.day_of_week, slot.slot_code):
            report.error(
                "HC-06",
                "巡考节次与考试时段不符",
                [entry.day_of_week, entry.slot_code],
                [slot.day_of_week, slot.slot_code],
                time_slot_id=sid,
            )
        ids = set(entry.teacher_ids)
        if len(ids) != patrol_count or len(entry.teacher_ids) != len(ids):
            report.error(
                "HC-06",
                "巡考人数不符或有重复人员",
                list(entry.teacher_ids),
                patrol_count,
                time_slot_id=sid,
            )
        patrol_by_slot[sid] = ids
        period = _period(slot)
        previous = patrol_by_period.setdefault(period, ids)
        if ids != previous:
            report.error(
                "HC-06", "同半天巡考人员不一致", sorted(ids), sorted(previous), time_slot_id=sid
            )
        for tid in ids:
            if tid not in teachers:
                report.error(
                    "HC-10",
                    "巡考教师不在输入名单",
                    tid,
                    "可用教师",
                    time_slot_id=sid,
                    teacher_id=tid,
                )
    for sid in sorted(scheduled - patrol_by_slot.keys()):
        report.error("HC-06", "有考试的时段缺少巡考记录", 0, 1, time_slot_id=sid)

    return patrol_by_slot


def _check_staff(exams, teachers, slots, patrol_by_slot, fixed_by_room, max_days, report):
    """按节次核对固定岗，按实际日期和半天核对巡考。"""
    fixed_by_slot = defaultdict(list)
    fixed_by_period = defaultdict(set)
    working = defaultdict(set)
    for exam in exams:
        sid = exam.time_slot_id
        slot = slots.get(sid)
        rooms = {r.classroom_id for r in exam.classroom_assignments}
        fixed = defaultdict(set)
        listed = []
        for assignment in exam.teacher_assignments:
            tid = assignment.teacher_id
            rid = assignment.classroom_id
            refs = {"exam_id": exam.id, "teacher_id": tid}
            if tid not in teachers or assignment.exam_id != exam.id:
                report.error(
                    "HC-10",
                    "监考教师不存在或引用了其他考试",
                    [tid, assignment.exam_id],
                    "本场考试的可用教师",
                    **refs,
                )
            if assignment.role == "fixed" and rid in rooms:
                if tid in teachers:
                    fixed[rid].add(tid)
                if slot:
                    fixed_by_slot[_day(slot), slot.slot_code, tid].append(exam.id)
                    fixed_by_period[_period(slot)].add(tid)
                    working[tid].add((_day(slot), slot.slot_code))
            elif assignment.role == "patrol" and rid is None:
                listed.append(tid)
            else:
                report.error(
                    "HC-16",
                    "监考角色或所属考场错误",
                    [assignment.role, rid],
                    "固定岗须绑定本场教室，巡考不绑定教室",
                    **refs,
                )
        for rid in rooms:
            if rid not in fixed_by_room:
                continue
            fixed_count = fixed_by_room[rid]
            if len(fixed[rid]) != fixed_count:
                report.error(
                    "HC-16",
                    f"考场 {rid} 固定监考人数不符",
                    len(fixed[rid]),
                    fixed_count,
                    exam_id=exam.id,
                    classroom_id=rid,
                    time_slot_id=sid,
                )
        if sorted(listed) != sorted(patrol_by_slot.get(sid, ())):
            report.error(
                "HC-06",
                "考试巡考人员与时段记录不一致",
                sorted(listed),
                sorted(patrol_by_slot.get(sid, ())),
                exam_id=exam.id,
                time_slot_id=sid,
            )

    for (day, code, tid), exam_ids in fixed_by_slot.items():
        if len(exam_ids) > 1:
            report.error(
                "HC-17",
                "教师同一节次重复监考",
                len(exam_ids),
                1,
                teacher_id=tid,
                day=day,
                slot_code=code,
                exam_ids=exam_ids,
            )
    patrol_by_period = defaultdict(set)
    for sid, ids in patrol_by_slot.items():
        patrol_by_period[_period(slots[sid])].update(ids)
    for period, ids in patrol_by_period.items():
        for tid in ids:
            working[tid].add(period)
        for tid in sorted(ids & fixed_by_period[period]):
            report.error(
                "HC-17",
                "同半天不能兼任固定岗与巡考",
                ["fixed", "patrol"],
                "只承担一种角色",
                teacher_id=tid,
                day=period[0],
                period=period[1],
            )
    _check_workload(working, teachers, max_days, report)


def _check_workload(working, teachers, max_days, report):
    for tid, duties in working.items():
        teacher = teachers.get(tid)
        if not teacher:
            continue
        if len(duties) > teacher.max_slots:
            report.error(
                "HC-05", f"教师 {tid} 监考场次超限", len(duties), teacher.max_slots, teacher_id=tid
            )
        days = {day for day, _ in duties}
        if max_days is not None and len(days) > max_days:
            report.error(
                "HC-18",
                f"教师 {tid} 监考天数超限",
                len(days),
                max_days,
                teacher_id=tid,
                days=sorted(days),
            )


def validate_schedule(
    *,
    courses: Sequence[Course],
    classrooms: Sequence[Classroom],
    teachers: Sequence[Teacher],
    time_slots: Sequence[TimeSlot],
    exams: Sequence[Exam],
    patrol_teachers: Sequence[PatrolResult],
    fixed_teachers_per_room: int = 2,
    patrol_teacher_count: int = 2,
    max_days: int | None = None,
) -> ValidationReport:
    """校验最终分卷明细。按班级人数核账，额外检查显式提供的学生名单。"""
    report = ValidationReport()
    for kind, rows in (
        ("课程", courses),
        ("教室", classrooms),
        ("教师", teachers),
        ("时段", time_slots),
        ("考试", exams),
    ):
        if not rows:
            report.error("HC-10", f"{kind}列表为空", 0, "至少一条", entity=kind)
        for identifier, count in Counter(r.id for r in rows).items():
            if count > 1:
                report.error("HC-10", f"{kind}编号重复", count, 1, entity=kind, id=identifier)
    if fixed_teachers_per_room < 1 or patrol_teacher_count < 1:
        report.error(
            "HC-10",
            "监考人数配置无效",
            [fixed_teachers_per_room, patrol_teacher_count],
            "每类岗位至少一人",
            entity="排考配置",
        )

    slots = {s.id: s for s in time_slots}
    _check_calendar(time_slots, report)
    course_map = {c.id: c for c in courses}
    _check_courses(course_map, exams, slots, report)
    roster = _check_roster(course_map, report)
    _check_rooms(exams, {r.id: r for r in classrooms}, slots, roster, report)
    fixed_by_room = {
        r.id: (
            max(2, fixed_teachers_per_room)
            if r.room_type in ("tiered", "lecture")
            else fixed_teachers_per_room
        )
        for r in classrooms
    }
    available = {t.id: t for t in teachers if getattr(t, "is_active", True)}
    patrol_by_slot = _check_patrol(
        exams, available, slots, patrol_teachers, patrol_teacher_count, report
    )
    _check_staff(exams, available, slots, patrol_by_slot, fixed_by_room, max_days, report)
    return report
