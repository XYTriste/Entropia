"""先试排整门课，所有分卷均可落座后才登记占用。"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .ab_split import split_ab_classes, split_ab_classes_major_preferred
from .classroom_alloc import allocate_classrooms
from .models import (
    Class,
    Classroom,
    Course,
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    TimeSlot,
)
from .validation import ValidationIssue


@dataclass
class _Occupancy:
    public: bool = False
    class_ids: set[int] = field(default_factory=set)
    student_ids: set[int] = field(default_factory=set)
    room_ids: set[int] = field(default_factory=set)
    fixed_posts: int = 0


def _day(slot: TimeSlot) -> str:
    return slot.exam_date or str(slot.day_of_week)


def _course_order(course: Course):
    size = sum(link.class_.student_count for link in course.class_links if link.class_)
    return (course.course_type != "public", -size, course.id)


class CoursePlanner:
    def __init__(
        self,
        *,
        time_slots: list[TimeSlot],
        classrooms: list[Classroom],
        available_teachers: int,
        fixed_teachers_per_room: int,
        patrol_teacher_count: int,
        classroom_priority_rules: list[dict] | None,
        ab_major_preference: bool,
        ab_major_tolerance: float,
    ):
        self.slots = sorted(time_slots, key=lambda s: (_day(s), s.slot_code, s.id))
        self.calendar = {(_day(slot), slot.slot_code): slot for slot in self.slots}
        self.classrooms = classrooms
        self.room_posts = {
            r.id: (
                max(fixed_teachers_per_room, 2)
                if r.room_type in ("tiered", "lecture")
                else fixed_teachers_per_room
            )
            for r in classrooms
        }
        self.available_teachers = available_teachers
        self.patrol_count = patrol_teacher_count
        self.priority = classroom_priority_rules
        self.major_preference = ab_major_preference
        self.tolerance = ab_major_tolerance
        self.busy: dict[int, _Occupancy] = defaultdict(_Occupancy)
        self.exams: list[Exam] = []

    def plan(
        self, courses: list[Course], retained: list[Exam] | None = None, *, progress=None
    ) -> tuple[list[Exam], list[ValidationIssue]]:
        for rule in self.priority or []:
            if (
                not isinstance(rule, dict)
                or not isinstance(rule.get("priority"), (int, float))
                or not isinstance(rule.get("patterns"), list)
                or not all(isinstance(p, str) for p in rule["patterns"])
            ):
                return [], [
                    ValidationIssue(
                        "ROOM_PRIORITY_CONFIG",
                        "教室优先级配置无效",
                        {},
                        None,
                        "数值优先级与教室名称匹配列表",
                    )
                ]
        issues = []
        kept = set()
        for exam in retained or []:
            kept.add(exam.course_id)
            exam.preserved = True
            members = {
                a.class_id for room in exam.classroom_assignments for a in room.class_assignments
            }
            groups = [l.class_ for l in exam.course.class_links if l.class_id in members]
            self._reserve(exam, groups, exam.course.course_type == "public")
        # 局部重排保留的编号可能不连续。新编号从已有最大值之后开始。
        self.next_exam_id = max((e.id for e in self.exams), default=0) + 1
        previous = 15
        for index, course in enumerate(sorted(courses, key=_course_order), 1):
            if course.id not in kept:
                issue = self._place(course)
                if issue:
                    issues.append(issue)
            percent = 15 + 35 * index // len(courses)
            if progress and percent > previous:
                progress(percent, f"已处理 {index}/{len(courses)} 门课程")
                previous = percent
        return self.exams, issues

    def _place(self, course: Course) -> ValidationIssue | None:
        def failure(code, message, **objects):
            return ValidationIssue(
                code,
                f"课程 {course.id} 未排入，{message}",
                {"course_id": course.id, **objects},
                0,
                1,
            )

        classes = sorted(
            (link.class_ for link in course.class_links if link.class_), key=lambda c: c.id
        )
        if (
            not classes
            or len(classes) != len(course.class_links)
            or any(c.student_count <= 0 for c in classes)
        ):
            return failure("INVALID_ROSTER", "请检查关联班级及登记人数")
        papers = [classes]
        if course.needs_ab:
            a, b = (
                split_ab_classes_major_preferred(classes, self.tolerance)
                if self.major_preference
                else split_ab_classes(classes)
            )
            if not a or not b:
                return failure("AB_EMPTY_GROUP", "AB 卷需要两个非空班级组")
            papers = [a, b]

        public = course.course_type == "public"
        candidates = self.slots
        if public:
            candidates = [s for s in self.slots if s.id == course.dept_assigned_time_slot_id]
            if not candidates or (
                course.dept_assigned_date and course.dept_assigned_date != candidates[0].day_of_week
            ):
                return failure(
                    "PUBLIC_SLOT_UNAVAILABLE",
                    "指定时段缺失或与指定星期不一致",
                    time_slot_id=course.dept_assigned_time_slot_id,
                )

        reason = (
            failure("AB_PAIR_UNAVAILABLE", "没有可用的同日连续时段对")
            if course.needs_ab
            else failure("NO_SLOT", "没有可用时段")
        )
        for first in candidates:
            slots = [first]
            if course.needs_ab:
                next_code = {"T1": "T2", "T3": "T4"}.get(first.slot_code)
                second = self.calendar.get((_day(first), next_code)) if next_code else None
                if not second or not first.is_continuous:
                    if public:
                        return failure(
                            "AB_PAIR_UNAVAILABLE",
                            "指定时段不能组成同日连续的 T1/T2 或 T3/T4",
                            time_slot_id=first.id,
                        )
                    continue
                slots.append(second)

            if any(self.busy[s.id].room_ids and self.busy[s.id].public != public for s in slots):
                continue

            trial = []
            for slot, groups in zip(slots, papers, strict=True):
                exam_id = self.next_exam_id + len(trial)
                label = ("A" if not trial else "B") if course.needs_ab else None
                exam = self._try_paper(course, slot, groups, exam_id, label)
                if isinstance(exam, ValidationIssue):
                    reason = exam
                    break
                trial.append(exam)
            else:
                for exam, groups in zip(trial, papers, strict=True):
                    self._reserve(exam, groups, public)
                self.next_exam_id += len(trial)
                return None
        return reason

    def _try_paper(
        self, course: Course, slot: TimeSlot, groups: list[Class], exam_id: int, label: str | None
    ) -> Exam | ValidationIssue:
        occupied = self.busy[slot.id]
        refs = {"course_id": course.id, "time_slot_id": slot.id}
        conflicts = [
            c.id
            for c in groups
            if c.id in occupied.class_ids or not occupied.student_ids.isdisjoint(c.student_ids)
        ]
        if conflicts:
            return ValidationIssue(
                "CANDIDATE_CONFLICT",
                f"课程 {course.id} 未排入，班级或学生已有考试",
                {**refs, "class_ids": conflicts},
                len(conflicts),
                0,
            )

        rooms = self._rooms(groups, occupied, exam_id)
        if not rooms:
            seats = sum(
                r.capacity for r in self.classrooms if r.is_active and r.id not in occupied.room_ids
            )
            count = sum(c.student_count for c in groups)
            if seats < count:
                return ValidationIssue(
                    "ROOM_CAPACITY",
                    f"课程 {course.id} 未排入，时段 {slot.id} 剩余座位不足",
                    refs,
                    seats,
                    count,
                )
            return ValidationIssue(
                "ROOMS_UNAVAILABLE",
                f"课程 {course.id} 未排入，未找到满足混班与拆班要求的分配",
                refs,
                0,
                "每室最多两个班，每班最多三间教室",
            )
        needed = (
            occupied.fixed_posts
            + sum(self.room_posts[r.classroom_id] for r in rooms)
            + self.patrol_count
        )
        if needed > self.available_teachers:
            return ValidationIssue(
                "INSUFFICIENT_STAFF",
                f"课程 {course.id} 未排入，时段 {slot.id} 固定监考和巡考人手不足",
                refs,
                self.available_teachers,
                needed,
            )
        return Exam(
            id=exam_id,
            course_id=course.id,
            time_slot_id=slot.id,
            exam_label=label,
            status="scheduled",
            course=course,
            time_slot=slot,
            classroom_assignments=rooms,
        )

    def _reserve(self, exam: Exam, groups: list[Class], public: bool) -> None:
        occupied = self.busy[exam.time_slot_id]
        occupied.public = public
        occupied.class_ids.update(c.id for c in groups)
        occupied.student_ids.update(sid for c in groups for sid in c.student_ids)
        for room in exam.classroom_assignments:
            occupied.room_ids.add(room.classroom_id)
            occupied.fixed_posts += self.room_posts[room.classroom_id]
        self.exams.append(exam)

    def _rooms(
        self, groups: list[Class], occupied: _Occupancy, exam_id: int
    ) -> list[ExamClassroom]:
        # 优先整班单独用室，如果场地或同时到岗人数紧张，再尝试合并小班。
        best = []
        best_cost = float("inf")
        budget = self.available_teachers - self.patrol_count - occupied.fixed_posts
        choices = [(False, self.classrooms), (True, self.classrooms)]
        # 固定岗配置为 1 时，普通教室比阶梯教室少用一名教师。
        if len(set(self.room_posts.values())) > 1:
            choices.append((True, [r for r in self.classrooms if self.room_posts[r.id] == 1]))
        for compact, candidates in choices:
            rooms = allocate_classrooms(
                student_count=sum(c.student_count for c in groups),
                classes=groups,
                classrooms=candidates,
                excluded_room_ids=occupied.room_ids,
                priority_rules=self.priority,
                compact=compact,
            )
            demand = sum(self.room_posts[r.classroom_id] for r in rooms)
            if rooms and demand < best_cost:
                best = rooms
                best_cost = demand
                if demand <= budget:
                    break
        return [
            ExamClassroom(
                exam_id,
                room.classroom_id,
                room.total_students,
                [ExamClassroomClass(c.id, count) for c, count in room.assignments],
            )
            for room in best
        ]
