"""用模拟数据独立检查最终排考明细，覆盖曾误报成功的五项验收用例。"""

from collections import Counter
from datetime import date, timedelta
from random import Random

import pytest

from app.engine.classroom_alloc import allocate_classrooms
from app.engine.models import Class, Classroom, Course, CourseClass, Teacher, TimeSlot
from app.engine.scheduler import SchedulingEngine
from app.engine.staffing import assign_staff


def course(cid, groups, slot=None, *, ab=False):
    return Course(
        cid,
        f"C{cid}",
        "public" if slot else "major",
        ab,
        dept_assigned_date=1 if slot else 0,
        dept_assigned_time_slot_id=slot or 0,
        class_links=[CourseClass(cid, g.id, g.grade, g) for g in groups],
    )


def schedule(
    courses,
    *,
    first_id=21,
    full_time=8,
    weeks=1,
    limit=5,
    part_time=2,
    room_count=3,
    seed=None,
    change_slots=None,
    **options,
):
    monday = date(2026, 6, 1)
    hours = [("08:30", "10:10"), ("10:20", "12:00"), ("14:00", "15:40"), ("15:50", "17:30")]
    slots = [
        TimeSlot(
            first_id + 20 * week + 4 * day + i,
            day + 1,
            f"T{i+1}",
            start,
            end,
            i in (0, 2),
            (monday + timedelta(weeks=week, days=day)).isoformat(),
        )
        for week in range(weeks)
        for day in range(5)
        for i, (start, end) in enumerate(hours)
    ]
    teachers = [
        Teacher(i + 1, f"T{i+1}", "full_time" if i < full_time else "part_time", limit)
        for i in range(full_time + part_time)
    ]
    rooms = [Classroom(i, f"R{i}", 30, "regular", True) for i in range(1, room_count + 1)]
    if change_slots:
        change_slots(slots)
    if seed is not None:
        rng = Random(seed)
        for items in [courses, rooms, teachers, slots, *(c.class_links for c in courses)]:
            rng.shuffle(items)
    engine = SchedulingEngine(max_days=1 if weeks == 2 else None, **options)
    return engine.run(courses, rooms, teachers, slots, exam_start_date=monday, exam_weeks=weeks)


def test_no_overlapping_courses_for_one_class():
    group = Class(1, "G", 20, 1, 1)
    result = schedule([course(1, [group]), course(2, [group])])
    assert result.success
    assert sorted(e.course_id for e in result.raw_exams) == [1, 2]
    for exam in result.raw_exams:
        assert [
            (a.class_id, a.student_count)
            for r in exam.classroom_assignments
            for a in r.class_assignments
        ] == [(1, 20)]
    assert len({e.time_slot_id for e in result.raw_exams}) == 2


def test_check_every_room_after_rebalancing():
    groups = [Class(i, f"G{i}", size, 1, 1) for i, size in enumerate((28, 12, 12), 1)]
    result = schedule([course(1, groups[:1], 21), course(2, groups[1:], 21)], full_time=4)
    assert result.success, result.violations
    assert sorted(r.total_students for e in result.raw_exams for r in e.classroom_assignments) == [
        24,
        28,
    ]
    assert sum(r.total_students for e in result.raw_exams for r in e.classroom_assignments) == 52
    for exam in result.raw_exams:
        for room in exam.classroom_assignments:
            teachers = {
                t.teacher_id
                for t in exam.teacher_assignments
                if t.role == "fixed" and t.classroom_id == room.classroom_id
            }
            assert len(teachers) == 2


@pytest.mark.parametrize("first_id", [21, 22])
def test_ab_uses_the_calendar_instead_of_primary_keys(first_id):
    groups = [Class(i, f"G{i}", 20, 1, 1) for i in (1, 2)]
    result = schedule([course(1, groups, first_id, ab=True)], first_id=first_id)
    assert result.success
    observed = sorted((e.exam_label, e.time_slot_id) for e in result.raw_exams)
    assert observed == [("A", first_id), ("B", first_id + 1)]


def test_two_mondays_count_as_two_working_days():
    courses = [course(i, [Class(i, f"G{i}", 20, 1, 1)], slot) for i, slot in [(1, 21), (2, 41)]]
    result = schedule(courses, full_time=4, weeks=2, limit=1)
    # 两个不同日期各需 2 名固定、2 名巡考。6 人各限一场，无可行方案。
    assert not result.success
    issue = result.validation.issues[0]
    assert (issue.code, issue.actual, issue.required) == ("STAFFING_CAPACITY", 6, 8)
    assert result.conflict_report.required_teacher_slots == 8
    assert result.conflict_report.total_teacher_slots == 6


@pytest.mark.parametrize("order", ["grouped", "alternating", 32, 67, 104])
def test_every_enrolment_is_present_once_without_conflicts(order):
    groups = [Class(i + 1, f"G{i+1}", 25, 2024, 1 + i // 8) for i in range(40)]
    courses = [course(i + 1, [g for g in groups if g.major_id == 1 + i // 3]) for i in range(15)]
    if order == "alternating":
        courses = [courses[3 * m + j] for j in range(3) for m in range(5)]
    expected = {(c.id, l.class_id): 25 for c in courses for l in c.class_links}
    result = schedule(
        courses,
        full_time=60,
        part_time=10,
        limit=8,
        room_count=16,
        seed=order if isinstance(order, int) else None,
    )
    assert result.success and result.validation.valid, result.violations
    counts = Counter()
    occupied = set()
    posts = set()
    for exam in result.raw_exams:
        slot = exam.time_slot
        when = (slot.exam_date, slot.slot_code)
        for room in exam.classroom_assignments:
            assert room.total_students <= 30
            teachers = [
                t.teacher_id
                for t in exam.teacher_assignments
                if t.role == "fixed" and t.classroom_id == room.classroom_id
            ]
            assert len(teachers) == 2
            for teacher in teachers:
                assert (teacher, when) not in posts
                posts.add((teacher, when))
            for a in room.class_assignments:
                assert (a.class_id, when) not in occupied
                occupied.add((a.class_id, when))
                counts[exam.course_id, a.class_id] += a.student_count
    assert counts == expected and sum(counts.values()) == 3000


def test_two_weeks_feasible_with_eight_teachers():
    courses = [course(i, [Class(i, f"G{i}", 20, 1, 1)], slot) for i, slot in [(1, 21), (2, 41)]]
    result = schedule(courses, full_time=6, weeks=2, limit=2)
    assert result.success
    assert len({t.teacher_id for e in result.raw_exams for t in e.teacher_assignments}) == 8


def test_even_different_class_ids_cannot_share_a_known_student():
    a, b = (Class(i, f"C{i}", 10, 1, 1, student_ids=(10,)) for i in (1, 2))
    result = schedule([course(1, [a]), course(2, [b])])
    assert result.success
    assert len({e.time_slot_id for e in result.raw_exams}) == 2


def test_locked_public_courses_cannot_move_even_if_their_classes_clash():
    group = Class(1, "A", 20, 1, 1)
    result = schedule([course(1, [group], 21), course(2, [group], 21)])
    assert not result.success and not result.validation.valid
    assert [e.time_slot_id for e in result.raw_exams] == [21]
    assert any(i.code == "CANDIDATE_CONFLICT" for i in result.validation.issues)


def test_ab_with_gaps_in_ids_and_public_exclusion():
    def renumber(slots):
        slots[0].id = 301
        slots[1].id = 7

    groups = [Class(i, f"G{i}", 20, 1, 1) for i in (1, 2, 3)]
    result = schedule(
        [course(1, groups[:2], 301, ab=True), course(2, groups[2:])],
        change_slots=renumber,
        seed=173,
    )
    assert result.success
    assert [(e.exam_label, e.time_slot_id) for e in result.raw_exams] == [
        ("A", 301),
        ("B", 7),
        (None, 23),
    ]
    assert result.exams[0].slot_code == "T1+T2"


@pytest.mark.parametrize(
    "change_slots",
    [
        lambda slots: slots.pop(1),
        lambda slots: setattr(slots[0], "is_continuous", False),
    ],
)
def test_ab_never_leaves_only_one_paper(change_slots):
    groups = [Class(i, f"G{i}", 20, 1, 1) for i in (1, 2)]
    result = schedule([course(1, groups, 21, ab=True)], change_slots=change_slots)
    assert not result.success and not result.raw_exams
    assert result.validation.issues[0].code == "AB_PAIR_UNAVAILABLE"


def test_failed_second_paper_does_not_consume_the_first_room():
    groups = [Class(i, f"G{i}", size, 1, 1) for i, size in enumerate((20, 40, 20), 1)]
    result = schedule(
        [course(1, groups[:2], 21, ab=True), course(2, groups[2:])],
        room_count=1,
        full_time=2,
        limit=5,
    )
    assert not result.success
    assert result.validation.issues[0].objects["time_slot_id"] == 22
    assert [(e.course_id, e.time_slot_id) for e in result.raw_exams] == [(2, 21)]


def test_unstaffed_room_can_never_be_successful(monkeypatch):
    # 模拟最后一次分配遗漏一人，即使求解器宣称成功也要独立拦截。
    def bad_staff(**kwargs):
        patrols, errors = assign_staff(**kwargs)
        exam = kwargs["exams"][0]
        exam.teacher_assignments.remove(
            next(t for t in exam.teacher_assignments if t.role == "fixed")
        )
        return patrols, errors

    monkeypatch.setattr("app.engine.scheduler.assign_staff", bad_staff)
    result = schedule([course(1, [Class(1, "G", 20, 1, 1)])])
    assert not result.success and not result.validation.valid
    assert any(i.actual == 1 and i.required == 2 for i in result.validation.issues)


def test_no_downgrade_to_one_teacher_when_resources_run_out():
    result = schedule([course(1, [Class(1, "G", 20, 1, 1)])], full_time=1)
    assert not result.success
    issue = result.validation.issues[0]
    assert (issue.code, issue.actual, issue.required) == ("INSUFFICIENT_STAFF", 3, 4)


@pytest.mark.parametrize(
    "capacities, size, expected",
    [([40, 10], 50, [40, 10]), ([40, 20, 10], 65, [35, 20, 10]), ([30, 30], 51, [26, 25])],
)
def test_capacity_aware_splits(capacities, size, expected):
    rooms = [
        Classroom(i, f"R{i}", capacity, "regular", True) for i, capacity in enumerate(capacities)
    ]
    assignments = allocate_classrooms(size, [Class(1, "C", size, 1, 1)], rooms)
    assert [a.total_students for a in assignments] == expected


def test_regular_room_can_use_one_fixed_teacher_without_relaxing_lecture_rule():
    groups = [Class(1, "G", 25, 1, 1)]
    rooms = [Classroom(1, "L", 80, "lecture", True), Classroom(2, "R", 30, "regular", True)]
    teachers = [Teacher(i, f"T{i}", "full_time", 1) for i in (1, 2, 3)]
    slots = [TimeSlot(55, 1, "T1", "08:00", "10:00", True, "2026-06-01")]
    result = SchedulingEngine(fixed_teachers_per_room=1).run(
        [course(1, groups)], rooms, teachers, slots
    )
    assert result.success and result.exams[0].classrooms[0].classroom_id == 2
    assert len(result.exams[0].teachers) == 1
    assert result.exams[0].teachers[0].teacher_name.startswith("T")


def test_room_shortage_reports_remaining_seats_and_required_headcount():
    result = schedule([course(1, [Class(1, "G", 95, 1, 1)])])
    assert not result.success
    issue = result.validation.issues[0]
    assert (issue.code, issue.actual, issue.required) == ("ROOM_CAPACITY", 90, 95)


@pytest.mark.parametrize(
    "options, code",
    [
        ({"max_solve_time": 0}, "STAFFING_TIMEOUT"),
        ({"classroom_priority_rules": [{"priority": 1}]}, "ROOM_PRIORITY_CONFIG"),
        ({"patrol_teacher_count": 0}, "STAFFING_CONFIG"),
    ],
)
def test_invalid_configs_and_timeouts_fail_closed(options, code):
    result = schedule([course(1, [Class(1, "G", 20, 1, 1)])], **options)
    assert not result.success
    assert result.validation.issues[0].code == code
