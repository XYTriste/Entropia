"""生成课程与考场，统一分配监考，再独立核验实际产出的全部明细。"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import date
from time import monotonic

from .models import (
    Classroom,
    ClassroomResult,
    ConflictReport,
    Course,
    Exam,
    ExamResult,
    SchedulingResult,
    Teacher,
    TeacherResult,
    TimeSlot,
)
from .placement import CoursePlanner
from .staffing import assign_staff
from .validation import ValidationIssue, validate_schedule


class SchedulingEngine:
    def __init__(
        self,
        max_solve_time: int = 300,
        fixed_teachers_per_room: int = 2,
        patrol_teacher_count: int = 2,
        patrol_group_rules: list[dict] | None = None,
        classroom_priority_rules: list[dict] | None = None,
        enable_max_days_constraint: bool = True,
        enable_day_continuity_constraint: bool = True,
        max_days: int | None = None,
        ab_major_preference: bool = False,
        ab_major_tolerance: float = 0.15,
    ) -> None:
        """
        参数:
            max_solve_time: 求解器最大运行时间（秒），默认300秒
            fixed_teachers_per_room: 每教室固定监考人数 (1 或 2)
            patrol_teacher_count: 每时段对流动监考人数
            patrol_group_rules: 流动监考分组规则
            classroom_priority_rules: 教室优先级规则
            enable_max_days_constraint: 是否启用最大监考天数约束（默认开启）
            enable_day_continuity_constraint: 是否启用日期连续性约束（默认开启）
            max_days: 最大监考天数上限（None=引擎自动计算）
        """
        self.max_solve_time: int = max_solve_time
        self.fixed_teachers_per_room: int = fixed_teachers_per_room
        self.patrol_teacher_count: int = patrol_teacher_count
        self.patrol_group_rules: list[dict] | None = patrol_group_rules
        self.classroom_priority_rules: list[dict] | None = classroom_priority_rules
        self.enable_max_days_constraint: bool = enable_max_days_constraint
        self.enable_day_continuity_constraint: bool = enable_day_continuity_constraint
        self.max_days: int | None = max_days
        self.ab_major_preference: bool = ab_major_preference
        self.ab_major_tolerance: float = ab_major_tolerance

    def run(
        self,
        courses: list[Course],
        classrooms: list[Classroom],
        teachers: list[Teacher],
        time_slots: list[TimeSlot],
        existing_schedule: dict | None = None,
        exam_start_date: date | None = None,
        exam_weeks: int = 1,
        retained_exams: list[Exam] | None = None,
        progress: Callable[[int, str], None] | None = None,
    ) -> SchedulingResult:
        """本次范围内生成草稿。最终明细是校验与摘要共同使用的唯一结果。"""
        start = monotonic()
        if progress:
            progress(15, "正在安排课程和考场")
        max_days = self.effective_max_days(time_slots)
        planner = CoursePlanner(
            time_slots=time_slots,
            classrooms=classrooms,
            available_teachers=sum(
                t.max_slots > 0 and getattr(t, "is_active", True) for t in teachers
            ),
            fixed_teachers_per_room=self.fixed_teachers_per_room,
            patrol_teacher_count=self.patrol_teacher_count,
            classroom_priority_rules=self.classroom_priority_rules,
            ab_major_preference=self.ab_major_preference,
            ab_major_tolerance=self.ab_major_tolerance,
        )
        if existing_schedule:
            exams = []
            issues = [
                ValidationIssue(
                    "UNSUPPORTED_INCREMENTAL", "尚不支持保留既有考表的增量排考", {}, True, False
                )
            ]
        elif exam_weeks > 1 and any(not s.exam_date for s in time_slots):
            exams = []
            issues = [
                ValidationIssue(
                    "MISSING_EXAM_DATE", "多周排考必须提供每个时段的实际日期", {}, None, "exam_date"
                )
            ]
        else:
            exams, issues = planner.plan(courses, retained_exams, progress=progress)
        if progress:
            progress(55, "正在分配固定监考与巡考")
        patrols, errors = assign_staff(
            exams=exams,
            teachers=sorted(teachers, key=lambda t: t.id),
            classrooms=classrooms,
            time_slots=time_slots,
            fixed_teachers_per_room=self.fixed_teachers_per_room,
            patrol_teacher_count=self.patrol_teacher_count,
            max_days=max_days,
            time_limit_seconds=min(self.max_solve_time, 30),
            patrol_group_rules=self.patrol_group_rules,
            enable_day_continuity_constraint=self.enable_day_continuity_constraint,
        )
        issues.extend(errors)
        if progress:
            progress(85, "正在独立核验排考硬约束")
        report = validate_schedule(
            courses=courses,
            classrooms=classrooms,
            teachers=teachers,
            time_slots=time_slots,
            exams=exams,
            patrol_teachers=patrols,
            fixed_teachers_per_room=self.fixed_teachers_per_room,
            patrol_teacher_count=self.patrol_teacher_count,
            max_days=max_days,
        )
        report.issues[:0] = issues
        messages = [issue.message for issue in report.issues]
        return SchedulingResult(
            success=report.valid,
            exams=_summaries(exams, classrooms, teachers),
            patrol_teachers=patrols,
            violations=messages,
            conflict_report=_capacity(exams, classrooms, teachers, planner, messages),
            solve_time=monotonic() - start,
            raw_exams=exams,
            validation=report,
        )

    def effective_max_days(self, time_slots: list[TimeSlot]) -> int | None:
        if not self.enable_max_days_constraint:
            return None
        if self.max_days is not None:
            return self.max_days
        dates = {s.exam_date or s.day_of_week for s in time_slots}
        return max(len(dates) - 1, 2)


def _summaries(exams, classrooms, teachers) -> list[ExamResult]:
    """按课程合并显示 AB 卷，保留逐卷逐室的原始明细供快照使用。"""
    room_names = {room.id: room.name for room in classrooms}
    teacher_names = {t.id: t.name for t in teachers}
    by_course = defaultdict(list)
    for exam in exams:
        by_course[exam.course_id].append(exam)
    results = []
    for papers in by_course.values():
        first = papers[0]
        rooms = [
            ClassroomResult(
                room.classroom_id,
                room_names.get(room.classroom_id, ""),
                [a.class_id for a in room.class_assignments],
                room.total_students,
            )
            for paper in papers
            for room in paper.classroom_assignments
        ]
        fixed = [
            TeacherResult(t.teacher_id, teacher_names.get(t.teacher_id, ""), t.role)
            for paper in papers
            for t in paper.teacher_assignments
            if t.role == "fixed"
        ]
        results.append(
            ExamResult(
                exam_id=first.id,
                course_id=first.course_id,
                course_name=first.course.name,
                time_slot_id=first.time_slot_id,
                day_of_week=first.time_slot.day_of_week,
                slot_code="+".join(p.time_slot.slot_code for p in papers),
                exam_label="A+B" if first.course.needs_ab else None,
                classrooms=rooms,
                teachers=fixed,
                total_students=sum(room.student_count for room in rooms),
                is_ab=first.course.needs_ab,
            )
        )
    return results


def _capacity(exams, classrooms, teachers, planner, messages) -> ConflictReport:
    """已落座场次的峰值座位需求与岗位总数。未排课程另列在问题明细中。"""
    loads = Counter()
    half_days = set()
    fixed = 0
    for exam in exams:
        slot = exam.time_slot
        half_days.add((slot.exam_date or slot.day_of_week, slot.slot_pair))
        for room in exam.classroom_assignments:
            loads[slot.id] += room.total_students
            fixed += planner.room_posts.get(room.classroom_id, 0)
    return ConflictReport(
        total_capacity=sum(r.capacity for r in classrooms if r.is_active),
        required_capacity=max(loads.values(), default=0),
        total_teacher_slots=sum(max(t.max_slots, 0) for t in teachers),
        required_teacher_slots=fixed + planner.patrol_count * len(half_days),
        bottlenecks=list(messages),
        suggestions=["请按校验明细核对课程、考试日历和可用资源，再重新排考"] if messages else [],
    )
