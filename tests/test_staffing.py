"""独立核对最终逐室岗位、半天巡考和个人负荷。"""

from collections import Counter

import pytest
from ortools.sat.python import cp_model

from app.engine.models import Classroom, Exam, ExamClassroom, ExamTeacher, Teacher, TimeSlot
from app.engine.staffing import assign_staff


def slot(sid, code="T1", day="2026-06-01"):
    return TimeSlot(sid, 1, code, "", "", False, day)


def exam(eid, sid, *rooms):
    return Exam(
        eid,
        eid,
        sid,
        classroom_assignments=[ExamClassroom(eid, cid, 20) for cid in rooms],
    )


def assign(exams, slots, teachers, **overrides):
    options = dict(
        fixed_teachers_per_room=1,
        patrol_teacher_count=1,
        max_days=None,
        time_limit_seconds=2,
    )
    options.update(overrides)
    return assign_staff(
        exams=exams,
        teachers=teachers,
        classrooms=[
            Classroom(1, "5-201", 30, "regular", True),
            Classroom(2, "5-202", 60, "lecture", True),
            Classroom(3, "东楼", 60, "tiered", True),
        ],
        time_slots=slots,
        **options,
    )


def test_staff_every_room_and_copy_one_patrol_to_all_exams():
    """没有原分配的考场也要配齐，跨节复用巡考只计一场。"""
    slots = [slot(41), slot(102, "T2")]
    exams = [exam(1, 41, 1, 2), exam(2, 41, 3), exam(3, 102, 1)]
    staff = [Teacher(i, str(i), "full_time", 1) for i in range(6)]
    staff += [Teacher(i, str(i), "part_time", 1) for i in (6, 7)]
    patrols, errors = assign(
        exams,
        slots,
        staff,
        patrol_teacher_count=2,
        patrol_group_rules=[
            {"group_name": "西", "patterns": ["5-2*"]},
            {"group_name": "东", "patterns": ["东楼"]},
            {"group_name": "未用", "patterns": ["7-*"]},
        ],
    )

    assert not errors
    assert [(p.time_slot_id, p.teacher_ids) for p in patrols] == [(41, [6, 7]), (102, [6, 7])]
    fixed_ids = []
    for e in exams:
        fixed = [a for a in e.teacher_assignments if a.role == "fixed"]
        assert Counter(a.classroom_id for a in fixed) == {
            r.classroom_id: 1 if r.classroom_id == 1 else 2 for r in e.classroom_assignments
        }
        fixed_ids.extend(a.teacher_id for a in fixed)
        assert all(a.exam_id == e.id for a in e.teacher_assignments)
        assert {
            a.teacher_id: a.patrol_group_name
            for a in e.teacher_assignments
            if a.role == "patrol" and a.classroom_id is None
        } == {6: "西", 7: "东"}
    assert sorted(fixed_ids) == list(range(6))


def test_joint_solution_prioritizes_personal_limits_over_teacher_type():
    """只有兼职能连监两节，专任必须承担半天巡考，先贪心排固定会失败。"""
    slots = [slot(5, "T3", None), slot(21, "T4", None)]
    exams = [exam(1, 5, 1), exam(2, 21, 1)]
    staff = [Teacher(1, "A", "full_time", 1), Teacher(2, "B", "part_time", 2)]
    patrol, errors = assign(exams, slots, staff, max_days=1)
    assert not errors
    assert [p.teacher_ids for p in patrol] == [[1], [1]]
    for e in exams:
        assert {(a.teacher_id, a.role) for a in e.teacher_assignments} == {
            (1, "patrol"),
            (2, "fixed"),
        }


def test_distinct_half_days_allow_role_change_but_share_daily_limit():
    # 两人各限三场，上午和下午须互换固定与巡考岗位。
    slots = [slot(i, f"T{i}") for i in range(1, 5)]
    exams = [exam(i, i, 1) for i in range(1, 5)]
    staff = [Teacher(i, str(i), "full_time", 3) for i in (1, 2)]
    patrol, errors = assign(exams, slots, staff, max_days=1)
    assert not errors and len(patrol) == 4
    assert patrol[0].teacher_ids == patrol[1].teacher_ids
    assert patrol[2].teacher_ids == patrol[3].teacher_ids
    assert patrol[0].teacher_ids != patrol[2].teacher_ids


@pytest.mark.parametrize("prefer_days", [False, True])
def test_two_mondays_share_neither_patrol_nor_attendance(prefer_days):
    slots = [slot(7), slot(9, "T1", "2026-06-08")]
    exams = [exam(1, 7, 1), exam(2, 9, 1)]
    staff = [Teacher(i, str(i), "full_time", 2) for i in range(4)]
    patrol, errors = assign(
        exams,
        slots,
        staff,
        max_days=1,
        enable_day_continuity_constraint=prefer_days,
    )
    assert not errors
    assert len(patrol) == 2 and patrol[0].teacher_ids != patrol[1].teacher_ids
    assert sorted(a.teacher_id for e in exams for a in e.teacher_assignments) == list(range(4))


def test_capacity_issue_reports_available_and_required_across_two_mondays():
    slots = [slot(21), slot(41, day="2026-06-08")]
    exams = [exam(1, 21, 1), exam(2, 41, 1)]
    staff = [Teacher(i, str(i), "full_time", 1) for i in range(6)]
    patrol, errors = assign(
        exams, slots, staff, max_days=1, fixed_teachers_per_room=2, patrol_teacher_count=2
    )
    (issue,) = errors
    assert not patrol and (issue.code, issue.actual, issue.required) == ("STAFFING_CAPACITY", 6, 8)
    assert issue.objects == {"time_slot_ids": [21, 41]}
    assert "共需 8 场" in issue.message and "最多可安排 6 场" in issue.message
    assert all(not e.teacher_assignments for e in exams)


def test_infeasible_combined_days_preserve_previous_assignments():
    # 两天各需五场，由于限一天且只四名教师，每天恰好两人出勤。
    # 总场次和总人天都够，但限一场的教师即使与限三场的搭配也填不满一天。
    slots = [
        slot(i, f"T{(i - 1) % 3 + 1}", "2026-06-01" if i <= 3 else "2026-06-08")
        for i in range(1, 7)
    ]
    exams = [exam(i, i, 1) for i in range(1, 7)]
    exams[0].teacher_assignments = [ExamTeacher(1, 1, "fixed", 1)]
    staff = [Teacher(i, str(i), "full_time", cap) for i, cap in enumerate((1, 3, 3, 3))]
    patrol, errors = assign(exams, slots, staff, max_days=1)
    (issue,) = errors
    assert not patrol and "无可行解" in issue.message
    assert (issue.code, issue.actual, issue.required) == (
        "STAFFING_INFEASIBLE",
        "INFEASIBLE",
        "FEASIBLE",
    )
    assert issue.objects == {"time_slot_ids": list(range(1, 7))}
    assert exams[0].teacher_assignments == [ExamTeacher(1, 1, "fixed", 1)]
    assert all(not e.teacher_assignments for e in exams[1:])
    assert not assign(exams, slots, staff, max_days=None)[1]


def test_limit_on_days_can_fail_even_when_total_capacity_is_sufficient():
    # 三人共可监六场，需求五场。但两个周一各需至少两人，每人限一天。
    slots = [slot(1), slot(2, "T2"), slot(3, "T1", "2026-06-08")]
    exams = [exam(i, i, 1) for i in (1, 2, 3)]
    staff = [Teacher(i, str(i), "full_time", 4) for i in range(3)]
    patrol, errors = assign(exams, slots, staff, max_days=1)
    (issue,) = errors
    assert not patrol and "4 人天" in issue.message and "3 人天" in issue.message
    assert (issue.code, issue.actual, issue.required) == ("STAFFING_DAYS", 3, 4)
    assert issue.objects == {"time_slot_ids": [1, 2, 3]}


def test_original_attendance_is_a_tiebreaker():
    slots = [slot(1), slot(2, day="2026-06-08")]
    exams = [exam(i, i, 1) for i in (1, 2)]
    staff = [Teacher(i, str(i), "full_time" if i <= 2 else "part_time", 2) for i in range(1, 5)]
    original = [
        [ExamTeacher(e.id, e.id, "fixed", 1), ExamTeacher(e.id, e.id + 2, "patrol")] for e in exams
    ]
    for e, assignments in zip(exams, original, strict=True):
        e.teacher_assignments = assignments.copy()
    patrol, errors = assign(exams, slots, staff)
    assert not errors and patrol
    assert [e.teacher_assignments for e in exams] == original


def test_unavailable_teachers_cannot_cover_missing_fixed_posts():
    exams = [exam(1, 1, 1)]
    staff = [Teacher(i, str(i), "full_time", 3) for i in range(4)]
    staff[0].max_slots = 0
    staff[1].is_active = False
    patrol, errors = assign(exams, [slot(1)], staff, fixed_teachers_per_room=2)
    (issue,) = errors
    assert not patrol and "固定监考 2 人" in issue.message and "巡考 1 人" in issue.message
    assert (issue.code, issue.actual, issue.required) == ("INSUFFICIENT_STAFF", 2, 3)
    assert issue.objects == {"time_slot_id": 1}
    assert not exams[0].teacher_assignments


def test_balance_fixed_posts_without_pulling_part_timers_away_from_patrol():
    slots = [slot(i, f"T{i}") for i in range(1, 5)]
    exams = [exam(i, i, 1) for i in range(1, 5)]
    staff = [Teacher(i, str(i), "full_time", 4) for i in range(4)]
    staff.append(Teacher(4, "E", "part_time", 2))
    patrol, errors = assign(exams, slots, staff, fixed_teachers_per_room=2)
    assert not errors
    assert [p.teacher_ids for p in patrol] == [[4]] * 4
    assert Counter(
        a.teacher_id for e in exams for a in e.teacher_assignments if a.role == "fixed"
    ) == {i: 2 for i in range(4)}


def test_no_exams_or_expired_time_budget():
    assert assign([], [], [], time_limit_seconds=0) == ([], [])
    e = exam(1, 1, 1)
    staff = [Teacher(i, str(i), "full_time", 1) for i in range(2)]
    patrol, errors = assign([e], [slot(1)], staff, time_limit_seconds=0)
    (issue,) = errors
    assert not patrol and "超时" in issue.message
    assert (issue.code, issue.actual, issue.required) == ("STAFFING_TIMEOUT", 0, "大于 0 秒")
    assert issue.objects == {"time_slot_ids": [1]}
    assert not e.teacher_assignments


def test_unknown_solver_status_is_timeout_not_proven_infeasibility(monkeypatch):
    monkeypatch.setattr(cp_model.CpSolver, "Solve", lambda solver, model: cp_model.UNKNOWN)
    e = exam(1, 5, 1)
    staff = [Teacher(i, str(i), "full_time", 1) for i in range(2)]
    patrol, errors = assign([e], [slot(5)], staff)
    (issue,) = errors
    assert not patrol and "超时" in issue.message
    assert (issue.code, issue.actual, issue.required) == ("STAFFING_TIMEOUT", "UNKNOWN", "FEASIBLE")
    assert issue.objects == {"time_slot_ids": [5]}
    assert not e.teacher_assignments


def test_bad_patrol_rules_fail_before_mutating_exams():
    e = exam(1, 1, 1)
    staff = [Teacher(i, str(i), "full_time", 1) for i in range(2)]
    patrol, errors = assign(
        [e], [slot(1)], staff, patrol_group_rules=[{"group_name": "西", "patterns": None}]
    )
    (issue,) = errors
    assert not patrol and "巡考分组" in issue.message and not e.teacher_assignments
    assert (issue.code, issue.actual, issue.required) == ("STAFFING_CONFIG", False, True)
    assert issue.objects == {"patrol_rule_index": 0}


@pytest.mark.parametrize(
    "exams, slots, message, actual, required",
    [
        ([exam(1, 1, 1), exam(2, 1, 1)], [slot(1)], "重复使用教室", 2, 1),
        ([exam(1, 1, 1), exam(2, 2, 2)], [slot(1), slot(2)], "对应多个时段", 2, 1),
        ([exam(1, 1, 4)], [slot(1)], "不存在或已停用", False, True),
        ([exam(1, 1)], [slot(1)], "缺少考场", 0, 1),
    ],
)
def test_invalid_sessions_fail_before_assigning(exams, slots, message, actual, required):
    patrol, errors = assign(exams, slots, [])
    (issue,) = errors
    assert not patrol and message in issue.message
    assert (issue.code, issue.actual, issue.required) == ("STAFFING_INPUT", actual, required)
    assert all(not e.teacher_assignments for e in exams)


def test_feasibility_retry_retains_hard_constraints(monkeypatch):
    """偏好寻优没有及时找到解，剩余预算仍保留角色互斥和个人上限。"""
    solve = cp_model.CpSolver.Solve
    attempts = []

    def solve_after_timeout(solver, model):
        attempts.append(model.HasObjective())
        if len(attempts) == 1:
            return cp_model.UNKNOWN
        return solve(solver, model)

    monkeypatch.setattr(cp_model.CpSolver, "Solve", solve_after_timeout)
    exams = [exam(1, 1, 1), exam(2, 2, 1)]
    staff = [Teacher(1, "A", "full_time", 1), Teacher(2, "B", "part_time", 2)]
    patrol, errors = assign(exams, [slot(1), slot(2, "T2")], staff, max_days=1)
    assert not errors and attempts == [True, False]
    assert [p.teacher_ids for p in patrol] == [[1], [1]]
    assert all(
        [a.teacher_id for a in e.teacher_assignments if a.role == "fixed"] == [2] for e in exams
    )
