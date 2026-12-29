"""直接构造原始考表并逐项破坏，避免校验器与求解器共享同一种错误。"""

import json
from copy import deepcopy
from dataclasses import replace

import pytest

from app.engine.models import (
    Class,
    Classroom,
    Course,
    CourseClass,
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    ExamTeacher,
    PatrolResult,
    Teacher,
    TimeSlot,
)
from app.engine.validation import ValidationIssue, ValidationReport, validate_schedule


@pytest.fixture
def plan():
    """两场专业课同半天，使用不连续、与考试顺序相反的主键。"""
    slots = [
        TimeSlot(92, 1, "T1", "08:30", "10:10", True, "2026-06-01"),
        TimeSlot(13, 1, "T2", "10:20", "12:00", False, "2026-06-01"),
    ]
    courses, exams = [], []
    for i, slot in enumerate(slots, 1):
        group = Class(i, f"班{i}", 20, 1, 1, student_ids=(100 + i,))
        courses.append(
            Course(i, f"课{i}", "major", False, class_links=[CourseClass(i, i, 1, group)])
        )
        exams.append(
            Exam(
                i,
                i,
                slot.id,
                status="scheduled",
                classroom_assignments=[ExamClassroom(i, i, 20, [ExamClassroomClass(i, 20)])],
                teacher_assignments=[
                    ExamTeacher(i, 2 * i - 1, "fixed", i),
                    ExamTeacher(i, 2 * i, "fixed", i),
                    ExamTeacher(i, 5, "patrol"),
                    ExamTeacher(i, 6, "patrol"),
                ],
            )
        )
    return {
        "courses": courses,
        "exams": exams,
        "time_slots": slots,
        "classrooms": [Classroom(i, f"考场{i}", 20, "regular", True) for i in (1, 2)],
        "teachers": [Teacher(i, f"教师{i}", "full_time", 2) for i in range(1, 9)],
        "patrol_teachers": [PatrolResult(s.id, 1, s.slot_code, [5, 6]) for s in slots],
    }


def issue(plan, code):
    report = validate_schedule(**plan)
    assert report.valid is False
    assert json.loads(json.dumps(report.as_dict(), allow_nan=False)) == report.as_dict()
    matches = [i for i in report.issues if i.code == code]
    assert matches, report.issues
    assert all(i.severity == "error" and i.objects and i.message for i in matches)
    return matches[0]


def simultaneous(plan):
    plan["exams"][1].time_slot_id = plan["time_slots"][0].id
    plan["patrol_teachers"].pop()


def split_exam(plan):
    course, other = plan["courses"]
    course.needs_ab = True
    course.class_links.append(replace(other.class_links[0], course_id=course.id))
    plan["courses"].pop()
    for exam, label in zip(plan["exams"], ["A", "B"]):
        exam.course_id = course.id
        exam.exam_label = label


@pytest.mark.parametrize("dated", [True, False])
def test_valid_plan_is_pure_and_json_safe(plan, dated):
    if not dated:
        for slot in plan["time_slots"]:
            slot.exam_date = None
    for teacher in plan["teachers"]:
        teacher.max_slots = 1
    original = deepcopy(plan)
    report = validate_schedule(**plan, max_days=1)
    assert report.as_dict() == {"valid": True, "issues": []}
    assert plan == original
    report.issues.append(ValidationIssue("SOLVER", "求解失败", {}, 0, 1))
    assert not report.valid
    assert ValidationReport().valid


def test_empty_scope_and_missing_exams(plan):
    plan["exams"].clear()
    assert issue(plan, "HC-11").actual == []
    plan["courses"].clear()
    issue(plan, "HC-10")


def test_duplicate_session_and_duplicate_inputs(plan):
    plan["exams"].append(deepcopy(plan["exams"][0]))
    assert issue(plan, "HC-10").objects["entity"] == "考试"
    assert issue(plan, "HC-11").actual == [None, None]


@pytest.mark.parametrize(
    "invalid",
    ["teacher", "room", "course", "group", "calendar", "link", "pending", "role", "course_type"],
)
def test_invalid_references_and_states(plan, invalid):
    exam = plan["exams"][0]
    course = plan["courses"][0]
    code = "HC-10"
    if invalid == "teacher":
        exam.teacher_assignments[0].teacher_id = 900
    elif invalid == "room":
        plan["classrooms"][0].is_active = False
    elif invalid == "course":
        exam.course_id = 900
    elif invalid == "group":
        exam.classroom_assignments[0].class_assignments[0].class_id = 900
        code = "HC-12"
    elif invalid == "calendar":
        exam.time_slot_id = 900
        code = "HC-20"
    elif invalid == "link":
        course.class_links[0].class_id = 900
    elif invalid == "pending":
        exam.status = "pending"
        code = "HC-11"
    elif invalid == "role":
        exam.teacher_assignments[0].role = "unknown"
        code = "HC-16"
    elif invalid == "course_type":
        course.course_type = "unknown"
    issue(plan, code)


@pytest.mark.parametrize(
    "field,value",
    [
        ("start_time", "10:09"),
        ("start_time", "10:xx"),
        ("start_time", "1:00"),
        ("end_time", "09:10"),
        ("end_time", "24:15"),
        ("slot_code", "T1"),
        ("slot_code", "T5"),
        ("exam_date", None),
        ("exam_date", "2026-02-30"),
        ("exam_date", "2026-06-02"),
    ],
)
def test_calendar_rejects_invalid_or_overlapping_slots(plan, field, value):
    setattr(plan["time_slots"][1], field, value)
    issue(plan, "HC-20")


def test_undated_template_checks_clock_overlap(plan):
    for slot in plan["time_slots"]:
        slot.exam_date = None
    plan["time_slots"][1].start_time = "10:00"
    issue(plan, "HC-20")


def test_parallel_courses_share_patrol_only(plan):
    simultaneous(plan)
    assert validate_schedule(**plan).valid
    group = plan["courses"][0].class_links[0].class_
    plan["courses"][1].class_links[0] = CourseClass(2, 1, 1, group)
    plan["exams"][1].classroom_assignments[0].class_assignments[0].class_id = 1
    assert issue(plan, "HC-13").objects["class_id"] == 1
    plan["courses"][1].class_links[0].class_ = replace(group, major_id=9)
    issue(plan, "HC-10")


def test_partial_student_lists_can_reveal_overlap_across_classes(plan):
    plan["courses"][1].class_links[0].class_.student_ids = (101, 102)
    assert validate_schedule(**plan).valid
    simultaneous(plan)
    assert issue(plan, "HC-14").objects["student_id"] == 101


def test_parallel_course_room_and_teacher_conflicts(plan):
    simultaneous(plan)
    exam = plan["exams"][1]
    exam.classroom_assignments[0].classroom_id = 1
    for t in exam.teacher_assignments[:2]:
        t.classroom_id = 1
    exam.teacher_assignments[0].teacher_id = 1
    assert issue(plan, "HC-15").objects["classroom_id"] == 1
    assert issue(plan, "HC-17").objects["teacher_id"] == 1


@pytest.mark.parametrize("first,second", [("T1", "T2"), ("T3", "T4")])
def test_ab_follows_real_slots_and_public_assignment(plan, first, second):
    split_exam(plan)
    course = plan["courses"][0]
    course.course_type = "public"
    course.dept_assigned_date = 1
    course.dept_assigned_time_slot_id = 92
    for slot, patrol, code in zip(plan["time_slots"], plan["patrol_teachers"], (first, second)):
        slot.slot_code = patrol.slot_code = code
    assert validate_schedule(**plan).valid
    course.dept_assigned_time_slot_id = 13
    issue(plan, "HC-02")


def test_major_must_not_use_public_slot(plan):
    simultaneous(plan)
    public = plan["courses"][0]
    public.course_type = "public"
    public.dept_assigned_time_slot_id = 92
    issue(plan, "HC-08")


def test_ab_must_have_two_nonempty_papers_on_one_day(plan):
    split_exam(plan)
    plan["time_slots"][1].exam_date = "2026-06-08"
    issue(plan, "HC-01")
    plan["time_slots"][1].slot_code = "T3"
    issue(plan, "HC-19")
    plan["exams"].pop()
    issue(plan, "HC-11")


def test_ab_cannot_split_one_class_even_when_headcount_balances(plan):
    split_exam(plan)
    plan["courses"][0].class_links.pop()
    for exam in plan["exams"]:
        exam.classroom_assignments[0] = ExamClassroom(
            exam.id, exam.id, 10, [ExamClassroomClass(1, 10)]
        )
    assert issue(plan, "HC-07").actual == ["A", "B"]


def test_split_class_can_use_two_rooms_in_one_exam(plan):
    exam = plan["exams"][0]
    exam.classroom_assignments = [
        ExamClassroom(1, rid, n, [ExamClassroomClass(1, n)]) for rid, n in [(1, 12), (2, 8)]
    ]
    exam.teacher_assignments.extend([ExamTeacher(1, i, "fixed", 2) for i in (7, 8)])
    assert validate_schedule(**plan).valid
    exam.teacher_assignments = exam.teacher_assignments[:-2]
    missing = issue(plan, "HC-16")
    assert (missing.actual, missing.required, missing.objects["classroom_id"]) == (0, 2, 2)


def test_coverage_is_per_class_even_when_exam_total_matches(plan):
    course = plan["courses"][0]
    room = plan["exams"][0].classroom_assignments[0]
    course.class_links[0].class_.student_count = 10
    course.class_links.append(CourseClass(1, 3, 1, Class(3, "三班", 10, 1, 1)))
    room.class_assignments = [ExamClassroomClass(1, 9), ExamClassroomClass(3, 11)]
    mismatch = issue(plan, "HC-12")
    assert (mismatch.actual, mismatch.required) == (9, 10)


def test_capacity_uses_detail_not_just_total_and_no_more_than_two_groups(plan):
    room = plan["exams"][0].classroom_assignments[0]
    for i in (3, 4):
        plan["courses"][0].class_links.append(CourseClass(1, i, 1, Class(i, str(i), 2, 1, 1)))
        room.class_assignments.append(ExamClassroomClass(i, 2))
    assert issue(plan, "HC-03").actual == 3
    assert issue(plan, "HC-04").actual == 24
    issue(plan, "HC-12")


@pytest.mark.parametrize("tiered", ["lecture", "tiered"])
def test_tiered_rooms_still_need_two_fixed_teachers(plan, tiered):
    plan["fixed_teachers_per_room"] = 1
    plan["classrooms"][0].room_type = tiered
    plan["exams"][1].teacher_assignments.pop(0)
    assert validate_schedule(**plan).valid
    plan["exams"][0].teacher_assignments[0].teacher_id = 2
    assert issue(plan, "HC-16").required == 2
    issue(plan, "HC-17")


@pytest.mark.parametrize(
    "defect",
    [
        "missing",
        "duplicate",
        "short",
        "excess",
        "same_teacher",
        "different_half_team",
        "exam_mismatch",
    ],
)
def test_patrol_coverage(plan, defect):
    patrols = plan["patrol_teachers"]
    if defect == "missing":
        patrols.pop()
    elif defect == "duplicate":
        patrols.append(deepcopy(patrols[0]))
    elif defect == "short":
        patrols[0].teacher_ids.pop()
    elif defect == "excess":
        patrols[0].teacher_ids.append(7)
    elif defect == "same_teacher":
        patrols[0].teacher_ids = [5, 5]
    elif defect == "different_half_team":
        patrols[1].teacher_ids = [7, 8]
        for t, new in zip(plan["exams"][1].teacher_assignments[2:], (7, 8)):
            t.teacher_id = new
    elif defect == "exam_mismatch":
        plan["exams"][0].teacher_assignments.pop()
    issue(plan, "HC-06")


def test_no_fixed_duty_during_same_half_day_patrol(plan):
    plan["exams"][1].teacher_assignments[0].teacher_id = 5
    assert issue(plan, "HC-17").objects["teacher_id"] == 5


def test_patrol_and_fixed_duty_in_different_half_days(plan):
    slot = plan["time_slots"][1]
    slot.slot_code = plan["patrol_teachers"][1].slot_code = "T3"
    plan["patrol_teachers"][1].teacher_ids = [3, 6]
    plan["exams"][1].teacher_assignments[0].teacher_id = 5
    plan["exams"][1].teacher_assignments[2].teacher_id = 3
    assert validate_schedule(**plan, max_days=1).valid
    plan["teachers"][4].max_slots = 1
    assert issue(plan, "HC-05").objects["teacher_id"] == 5


def test_same_weekday_in_different_weeks_counts_two_patrol_shifts_and_days(plan):
    plan["time_slots"][1].exam_date = "2026-06-08"
    plan["max_days"] = 1
    plan["teachers"][4].max_slots = 1
    count = issue(plan, "HC-05")
    assert (count.actual, count.required) == (2, 1)
    assert issue(plan, "HC-18").objects["days"] == ["2026-06-01", "2026-06-08"]


def test_fixed_workload_is_per_slot(plan):
    plan["teachers"][0].max_slots = 1
    plan["exams"][1].teacher_assignments[0].teacher_id = 1
    assert issue(plan, "HC-05").actual == 2


def test_cannot_disable_patrol_by_passing_zero(plan):
    plan["patrol_teacher_count"] = 0
    issue(plan, "HC-10")


@pytest.mark.parametrize("sizes", [(8, 7, 5), (5, 5, 5, 5)])
def test_class_split_limit_is_three_rooms_per_course(plan, sizes):
    plan["classrooms"].extend(Classroom(i, str(i), 20, "regular", True) for i in (3, 4))
    plan["teachers"].extend(Teacher(i, str(i), "full_time", 2) for i in (9, 10))
    exam = plan["exams"][0]
    exam.classroom_assignments = [
        ExamClassroom(1, rid, n, [ExamClassroomClass(1, n)]) for rid, n in enumerate(sizes, 1)
    ]
    exam.teacher_assignments.extend(
        ExamTeacher(1, tid, "fixed", rid)
        for rid, pair in enumerate(((3, 4), (7, 8), (9, 10))[: len(sizes) - 1], 2)
        for tid in pair
    )
    if len(sizes) == 3:
        assert validate_schedule(**plan).valid
    else:
        split = issue(plan, "HC-21")
        assert (split.actual, split.required, split.objects["class_id"]) == (4, 3, 1)
