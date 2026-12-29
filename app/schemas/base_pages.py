"""基础数据分页列表，统计值覆盖筛选后的全部记录。"""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel

from app.schemas.class_ import ClassResponse
from app.schemas.course import CourseClassLink, CourseResponse
from app.schemas.student import StudentResponse

T = TypeVar("T")


class BasePage(BaseModel, Generic[T]):
    total: int
    skip: int
    limit: int
    items: list[T]


class PageWithStats(BasePage[T], Generic[T]):
    stats: dict[str, int]


class StudentListItem(StudentResponse):
    class_name: str | None
    grade: int | None


class ClassListItem(ClassResponse):
    major_name: str | None


class CourseGroup(CourseClassLink):
    class_name: str | None


class AssignedSlot(BaseModel):
    id: int
    name: str
    dept_assigned_date: int
    dept_assigned_time_slot_id: int
    needs_ab: bool


class AssignedSlotList(BaseModel):
    items: list[AssignedSlot]


class CourseSlot(BaseModel):
    time_slot_id: int
    day_of_week: int
    day_name: str
    start_time: str
    end_time: str


class CourseListItem(CourseResponse):
    linked_classes: list[CourseGroup]
    linked_class_count: int
    schedule_status: Literal["unscheduled", "scheduled", "partial"]
    scheduled_class_count: int
    unscheduled_class_count: int
    scheduled_classes: list[CourseGroup]
    unscheduled_classes: list[CourseGroup]
    exam_count: int
    student_count: int
    a_student_count: int
    b_student_count: int
    scheduled_time_slots: list[CourseSlot]
