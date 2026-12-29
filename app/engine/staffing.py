"""在考场确定后，为整份考表同时分配固定监考和巡考。"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from time import monotonic

from ortools.sat.python import cp_model

from app.engine.models import Classroom, Exam, ExamTeacher, PatrolResult, Teacher, TimeSlot
from app.engine.teacher_alloc import _match_patrol_group
from app.engine.validation import ValidationIssue

Day = str | int
HalfDay = tuple[Day, int]


class _StaffingError(Exception):
    """在判定失败处保留实测值、所需值和关联对象。"""

    def __init__(self, code: str, message: str, actual, required, **objects):
        super().__init__(message)
        self.issue = ValidationIssue(code, message, objects, actual, required)


@dataclass
class _Session:
    slot: TimeSlot
    exams: list[Exam] = field(default_factory=list)
    room_needs: dict[int, int] = field(default_factory=dict)

    @property
    def day(self) -> Day:
        # 无日期的旧单周模板按星期计数。
        return getattr(self.slot, "exam_date", None) or self.slot.day_of_week

    @property
    def half_day(self) -> HalfDay:
        return self.day, self.slot.slot_pair


def _collect_sessions(
    exams: list[Exam],
    classrooms: list[Classroom],
    time_slots: list[TimeSlot],
    fixed_teachers_per_room: int,
) -> dict[int, _Session]:
    slots = {s.id: s for s in time_slots}
    rooms = {r.id: r for r in classrooms if r.is_active}
    if len(slots) != len(time_slots):
        raise _StaffingError(
            "STAFFING_INPUT",
            "时段编号重复，无法识别监考日期和节次",
            len(slots),
            len(time_slots),
            entity="不重复的时段编号",
        )
    sessions: dict[int, _Session] = {}
    seen = {}
    for exam in exams:
        sid = exam.time_slot_id
        if sid not in slots or slots[sid].slot_code not in ("T1", "T2", "T3", "T4"):
            raise _StaffingError(
                "STAFFING_INPUT",
                f"考试 {exam.id} 的时段 {sid} 缺失或节次无效",
                slots[sid].slot_code if sid in slots else None,
                "T1 至 T4",
                exam_id=exam.id,
                time_slot_id=sid,
            )
        if sid not in sessions:
            session = sessions[sid] = _Session(slots[sid])
            key = session.day, session.slot.slot_code
            if key in seen:
                raise _StaffingError(
                    "STAFFING_INPUT",
                    f"日期 {session.day} 节次 {session.slot.slot_code} 对应多个时段",
                    2,
                    1,
                    time_slot_ids=[seen[key], sid],
                )
            seen[key] = sid
        session = sessions[sid]
        session.exams.append(exam)
        if not exam.classroom_assignments:
            raise _StaffingError(
                "STAFFING_INPUT",
                f"考试 {exam.id} 缺少考场，无法安排监考",
                0,
                1,
                exam_id=exam.id,
                time_slot_id=sid,
            )
        for assignment in exam.classroom_assignments:
            cid = assignment.classroom_id
            if cid not in rooms:
                raise _StaffingError(
                    "STAFFING_INPUT",
                    f"考试 {exam.id} 的教室 {cid} 不存在或已停用",
                    False,
                    True,
                    exam_id=exam.id,
                    classroom_id=cid,
                    time_slot_id=sid,
                )
            if cid in session.room_needs:
                raise _StaffingError(
                    "STAFFING_INPUT",
                    f"时段 {sid} 重复使用教室 {cid}",
                    2,
                    1,
                    classroom_id=cid,
                    time_slot_id=sid,
                )
            minimum = 2 if rooms[cid].room_type in ("lecture", "tiered") else 1
            session.room_needs[cid] = max(minimum, fixed_teachers_per_room)
    return sessions


def _spread(
    model: cp_model.CpModel, counts: list[cp_model.IntVar], upper: int
) -> cp_model.LinearExpr:
    """同一类教师内部的场次极差。"""
    low = model.NewIntVar(0, upper, "min_count")
    high = model.NewIntVar(0, upper, "max_count")
    model.AddMinEquality(low, counts)
    model.AddMaxEquality(high, counts)
    return high - low


def _solve(
    sessions: dict[int, _Session],
    teachers: list[Teacher],
    patrol_count: int,
    max_days: int | None,
    prefer_existing_days: bool,
    deadline: float,
) -> tuple[dict[int, list[int]], dict[HalfDay, list[int]]]:
    """每节每位教师至多占一个固定岗，巡考变量由整个半天共享。"""
    demand = {sid: sum(s.room_needs.values()) for sid, s in sessions.items()}
    by_day = defaultdict(list)
    half_days = defaultdict(list)
    original_days = set()
    for sid, session in sessions.items():
        if demand[sid] + patrol_count > len(teachers):
            raise _StaffingError(
                "INSUFFICIENT_STAFF",
                f"时段 {sid} 需固定监考 {demand[sid]} 人、巡考 {patrol_count} 人，"
                f"仅有 {len(teachers)} 人可用",
                len(teachers),
                demand[sid] + patrol_count,
                time_slot_id=sid,
            )
        by_day[session.day].append(sid)
        half_days[session.half_day].append(sid)
        for exam in session.exams:
            original_days.update((a.teacher_id, session.day) for a in exam.teacher_assignments)

    # 每天最多承担该日有考试的节次数。天数受限时，取节次最多的几天作容量上界。
    day_lengths = sorted(map(len, by_day.values()), reverse=True)
    upper = sum(day_lengths[:max_days])
    capacity = sum(min(t.max_slots, upper) for t in teachers)
    required = sum(demand.values()) + patrol_count * len(half_days)
    if required > capacity:
        raise _StaffingError(
            "STAFFING_CAPACITY",
            f"固定监考和巡考共需 {required} 场，按个人场次和天数上限最多可安排 {capacity} 场",
            capacity,
            required,
            time_slot_ids=sorted(sessions),
        )
    if max_days is not None:
        # 每天出勤人数至少为当日最繁忙节次的同时到岗人数。
        min_days = sum(max(demand[sid] for sid in sids) + patrol_count for sids in by_day.values())
        day_capacity = sum(min(t.max_slots, max_days, len(by_day)) for t in teachers)
        if min_days > day_capacity:
            raise _StaffingError(
                "STAFFING_DAYS",
                f"监考至少需要 {min_days} 人天，按个人天数和场次上限仅有 {day_capacity} 人天",
                day_capacity,
                min_days,
                time_slot_ids=sorted(sessions),
            )

    # 局部重排必须原样保留未选与锁定考试。把既有教师占用也写入联合模型。
    pinned_fixed = set()
    pinned_patrol = set()
    for sid, session in sessions.items():
        for exam in session.exams:
            if exam.preserved:
                for post in exam.teacher_assignments:
                    if post.role == "fixed":
                        pinned_fixed.add((sid, post.teacher_id))
                    else:
                        pinned_patrol.add((session.half_day, post.teacher_id))

    model = cp_model.CpModel()
    fixed = {sid: [] for sid in sessions}
    patrol = {half: [] for half in half_days}
    fixed_loads = defaultdict(list)
    total_loads = defaultdict(list)
    other_roles = []
    new_days = []
    for teacher in teachers:
        x = {sid: model.NewBoolVar(f"fixed_{teacher.id}_{sid}") for sid in sessions}
        p = {h: model.NewBoolVar(f"patrol_{teacher.id}_{h}") for h in half_days}
        for half, sids in half_days.items():
            if (half, teacher.id) in pinned_patrol:
                model.Add(p[half] == 1)
            patrol[half].append(p[half])
            for sid in sids:
                if (sid, teacher.id) in pinned_fixed:
                    model.Add(x[sid] == 1)
                fixed[sid].append(x[sid])
                model.Add(x[sid] + p[half] <= 1)

        cap = min(teacher.max_slots, upper)
        fixed_count = model.NewIntVar(0, cap, f"fixed_count_{teacher.id}")
        total_count = model.NewIntVar(0, cap, f"total_count_{teacher.id}")
        model.Add(fixed_count == sum(x.values()))
        model.Add(total_count == fixed_count + sum(p.values()))
        kind = teacher.teacher_type
        fixed_loads[kind].append(fixed_count)
        total_loads[kind].append(total_count)
        other_roles.extend(x.values() if kind == "part_time" else p.values())

        if max_days is not None or prefer_existing_days:
            attendance = []
            for day, sids in by_day.items():
                used = model.NewBoolVar(f"attend_{teacher.id}_{day}")
                shifts = [x[sid] for sid in sids] + [p[h] for h in half_days if h[0] == day]
                model.AddMaxEquality(used, shifts)
                attendance.append(used)
                if prefer_existing_days and (teacher.id, day) not in original_days:
                    new_days.append(used)
            if max_days is not None:
                model.Add(sum(attendance) <= max_days)

    # 同一节的固定岗位没有教师与教室之间的差异约束。先选足不同教师，
    # 再按各室需求一一分配，避免为等价的考场排列建立大量对称变量。
    for sid in sessions:
        model.Add(sum(fixed[sid]) == demand[sid])
    for group in patrol.values():
        model.Add(sum(group) == patrol_count)

    # 优先专任固定、兼职巡考，再均衡同类教师的固定和总场次，最后减少新增出勤日。
    # 每级权重大于低级目标总和的上界，不用放宽任何硬约束。
    gaps = [
        _spread(model, counts, upper)
        for loads in (fixed_loads, total_loads)
        for counts in loads.values()
        if len(counts) > 1
    ]
    balance_weight = len(new_days) + 1
    role_weight = (len(gaps) * upper + 1) * balance_weight
    model.Minimize(sum(other_roles) * role_weight + sum(gaps) * balance_weight + sum(new_days))

    solver = _solve_with_deadline(model, deadline, sorted(sessions))

    def selected(variables):
        return [t.id for t, var in zip(teachers, variables, strict=True) if solver.Value(var)]

    return (
        {sid: selected(group) for sid, group in fixed.items()},
        {h: selected(group) for h, group in patrol.items()},
    )


def _solve_with_deadline(
    model: cp_model.CpModel, deadline: float, time_slot_ids: list[int]
) -> cp_model.CpSolver:
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 8
    # 不为证明偏好最优耗尽整段时间。尚未找到可行解时，用剩余预算专求可行解。
    solver.parameters.max_time_in_seconds = max(0, min(2, deadline - monotonic()))
    status = solver.Solve(model)
    if status == cp_model.UNKNOWN and monotonic() < deadline:
        model.ClearObjective()
        solver.parameters.max_time_in_seconds = max(0, deadline - monotonic())
        status = solver.Solve(model)
    if status == cp_model.INFEASIBLE:
        raise _StaffingError(
            "STAFFING_INFEASIBLE",
            "监考无可行解，无法同时满足逐室人数、半天巡考、角色互斥和个人场次、天数上限",
            "INFEASIBLE",
            "FEASIBLE",
            time_slot_ids=time_slot_ids,
        )
    if status == cp_model.UNKNOWN:
        raise _StaffingError(
            "STAFFING_TIMEOUT",
            "监考求解超时，未找到可行分配",
            "UNKNOWN",
            "FEASIBLE",
            time_slot_ids=time_slot_ids,
        )
    if status not in (cp_model.FEASIBLE, cp_model.OPTIMAL):
        raise _StaffingError(
            "STAFFING_MODEL_INVALID",
            "监考求解模型无效",
            solver.StatusName(status),
            "FEASIBLE",
            time_slot_ids=time_slot_ids,
        )

    return solver


def _assignments(
    sessions: dict[int, _Session],
    fixed: dict[int, list[int]],
    patrol: dict[HalfDay, list[int]],
    classrooms: list[Classroom],
    rules: list[dict],
) -> list[PatrolResult]:
    """同一半天按启用考场的并集匹配分组，各节各考试共用同一份巡考名单。"""
    room_names = {r.id: r.name for r in classrooms}
    names_by_half = defaultdict(set)
    for session in sessions.values():
        names_by_half[session.half_day].update(room_names[cid] for cid in session.room_needs)
    groups = {
        half: [
            rule["group_name"]
            for rule in rules
            if rule.get("group_name")
            and any(
                _match_patrol_group(name, pattern)
                for name in names
                for pattern in rule.get("patterns", [])
            )
        ]
        for half, names in names_by_half.items()
    }
    results = []
    for sid, session in sessions.items():
        slot = session.slot
        ids = patrol[session.half_day]
        results.append(PatrolResult(sid, slot.day_of_week, slot.slot_code, ids.copy()))
        group = groups[session.half_day]
        kept = {
            a.teacher_id
            for e in session.exams
            if e.preserved
            for a in e.teacher_assignments
            if a.role == "fixed"
        }
        available = (tid for tid in fixed[sid] if tid not in kept)
        for exam in session.exams:
            if exam.preserved:
                continue
            exam.teacher_assignments = [
                ExamTeacher(exam.id, next(available), "fixed", room.classroom_id)
                for room in exam.classroom_assignments
                for _ in range(session.room_needs[room.classroom_id])
            ] + [
                ExamTeacher(
                    exam.id,
                    tid,
                    "patrol",
                    patrol_group_name=group[i % len(group)] if group else None,
                )
                for i, tid in enumerate(ids)
            ]
    return results


def assign_staff(
    *,
    exams: list[Exam],
    teachers: list[Teacher],
    classrooms: list[Classroom],
    time_slots: list[TimeSlot],
    fixed_teachers_per_room: int,
    patrol_teacher_count: int,
    max_days: int | None,
    time_limit_seconds: float,
    patrol_group_rules: list[dict] | None = None,
    enable_day_continuity_constraint: bool = True,
) -> tuple[list[PatrolResult], list[ValidationIssue]]:
    """成功时回填全部监考；失败时保留原分配并返回原因。

    固定按节、巡考按半天计场次。max_days 是每人两类岗位出勤日期并集的
    硬上限，None 表示不限制。无初排时，出勤偏好使同一教师尽量集中出勤。
    """
    if not exams:
        return [], []
    deadline = monotonic() + time_limit_seconds
    try:
        if time_limit_seconds <= 0:
            raise _StaffingError(
                "STAFFING_TIMEOUT",
                "监考求解超时，未找到可行分配",
                time_limit_seconds,
                "大于 0 秒",
                time_slot_ids=sorted({e.time_slot_id for e in exams}),
            )
        if fixed_teachers_per_room < 1 or patrol_teacher_count < 1:
            raise _StaffingError(
                "STAFFING_CONFIG",
                "固定监考和巡考人数均须至少一人",
                [fixed_teachers_per_room, patrol_teacher_count],
                [1, 1],
                entity="固定与巡考人数",
            )
        if max_days is not None and max_days < 1:
            raise _StaffingError(
                "STAFFING_CONFIG",
                "有考试时最大监考天数必须为正",
                max_days,
                1,
                entity="最大监考天数",
            )
        teacher_count = len({t.id for t in teachers})
        if teacher_count != len(teachers):
            raise _StaffingError(
                "STAFFING_INPUT",
                "教师编号重复，无法生成监考安排",
                teacher_count,
                len(teachers),
                entity="不重复的教师编号",
            )
        for index, rule in enumerate(patrol_group_rules or []):
            if (
                not isinstance(rule, dict)
                or not isinstance(rule.get("group_name"), str)
                or not isinstance(rule.get("patterns"), list)
                or not all(isinstance(p, str) for p in rule["patterns"])
            ):
                raise _StaffingError(
                    "STAFFING_CONFIG",
                    "巡考分组规则缺少有效的分组名称或教室匹配模式",
                    False,
                    True,
                    patrol_rule_index=index,
                )
        available = [t for t in teachers if t.max_slots > 0 and getattr(t, "is_active", True)]
        sessions = _collect_sessions(exams, classrooms, time_slots, fixed_teachers_per_room)
        fixed, patrol = _solve(
            sessions,
            available,
            patrol_teacher_count,
            max_days,
            enable_day_continuity_constraint,
            deadline,
        )
    except _StaffingError as exc:
        return [], [exc.issue]
    return _assignments(sessions, fixed, patrol, classrooms, patrol_group_rules or []), []
