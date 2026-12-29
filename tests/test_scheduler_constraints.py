"""独立检查最终排考明细。严格预期失败仅接受复核时已经确认的业务错误。"""

from datetime import date, timedelta

import pytest

from app.engine.models import Class, Classroom, Course, CourseClass, Teacher, TimeSlot
from app.engine.scheduler import SchedulingEngine


def course(cid, groups, slot=None, *, ab=False):
    return Course(
        cid, f"C{cid}", "public" if slot else "major", ab,
        dept_assigned_date=1 if slot else 0,
        dept_assigned_time_slot_id=slot or 0,
        class_links=[CourseClass(cid, g.id, g.grade, g) for g in groups],
    )


def schedule(courses, *, first_id=21, full_time=8, weeks=1, limit=5):
    monday = date(2026, 6, 1)
    hours = [("08:30", "10:10"), ("10:20", "12:00"), ("14:00", "15:40"), ("15:50", "17:30")]
    slots = [
        TimeSlot(
            first_id + 20 * week + 4 * day + i, day + 1, f"T{i+1}", start, end,
            i in (0, 2), (monday + timedelta(weeks=week, days=day)).isoformat(),
        )
        for week in range(weeks) for day in range(5) for i, (start, end) in enumerate(hours)
    ]
    teachers = [
        Teacher(i + 1, f"T{i+1}", "full_time" if i < full_time else "part_time", limit)
        for i in range(full_time + 2)
    ]
    rooms = [Classroom(i, f"R{i}", 30, "regular", True) for i in (1, 2, 3)]
    engine = SchedulingEngine(max_days=1 if weeks == 2 else None)
    return engine.run(courses, rooms, teachers, slots, exam_start_date=monday, exam_weeks=weeks)


@pytest.mark.xfail(strict=True, raises=pytest.fail.Exception, reason="同班两门专业课同段却返回成功")
def test_no_overlapping_courses_for_one_class():
    group = Class(1, "G", 20, 1, 1)
    result = schedule([course(1, [group]), course(2, [group])])
    assert result.success
    assert sorted(e.course_id for e in result.raw_exams) == [1, 2]
    for exam in result.raw_exams:
        assert [(a.class_id, a.student_count)
                for r in exam.classroom_assignments for a in r.class_assignments] == [(1, 20)]
    if len({e.time_slot_id for e in result.raw_exams}) != 2:
        pytest.fail("同一个班级被同时安排参加两门考试")


@pytest.mark.xfail(strict=True, raises=pytest.fail.Exception, reason="有考生的考场缺固定监考却返回成功")
def test_check_every_room_after_rebalancing():
    groups = [Class(i, f"G{i}", size, 1, 1) for i, size in enumerate((28, 12, 12), 1)]
    result = schedule([course(1, groups[:1], 21), course(2, groups[1:], 21)], full_time=4)
    if not result.success:
        assert result.violations
        return
    assert sum(r.total_students for e in result.raw_exams for r in e.classroom_assignments) == 52
    for exam in result.raw_exams:
        for room in exam.classroom_assignments:
            teachers = {t.teacher_id for t in exam.teacher_assignments
                        if t.role == "fixed" and t.classroom_id == room.classroom_id}
            if room.total_students and len(teachers) < 2:
                pytest.fail(f"考场 {room.classroom_id} 只有 {len(teachers)} 名固定监考")


@pytest.mark.parametrize("first_id", [
    21,
    pytest.param(22, marks=pytest.mark.xfail(
        strict=True, raises=pytest.fail.Exception, reason="AB 连排依赖时段主键取余")),
])
def test_ab_uses_the_calendar_instead_of_primary_keys(first_id):
    groups = [Class(i, f"G{i}", 20, 1, 1) for i in (1, 2)]
    result = schedule([course(1, groups, first_id, ab=True)], first_id=first_id)
    assert result.success
    observed = sorted((e.exam_label, e.time_slot_id) for e in result.raw_exams)
    if observed == [("A", first_id), ("B", first_id)]:
        pytest.fail("A、B 两卷被排在同一节次")
    assert observed == [("A", first_id), ("B", first_id + 1)]


@pytest.mark.xfail(strict=True, raises=pytest.fail.Exception, reason="不同周的周一巡考被合并计数")
def test_two_mondays_count_as_two_working_days():
    courses = [course(i, [Class(i, f"G{i}", 20, 1, 1)], slot) for i, slot in [(1, 21), (2, 41)]]
    result = schedule(courses, full_time=4, weeks=2, limit=1)
    # 两个不同日期各需 2 名固定、2 名巡考。6 人各限一场，无可行方案。
    patrols = {p.time_slot_id: set(p.teacher_ids) for p in result.patrol_teachers}
    if result.success and patrols.get(21, set()) & patrols.get(41, set()):
        pytest.fail("同一教师跨两周巡考，超过一天一场的总上限")
    assert not result.success
    assert result.violations
