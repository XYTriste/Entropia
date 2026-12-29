"""排考报表的公开字段。JSON、OpenAPI 和下载客户端共用这一结构。"""

import re
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, model_validator


def _printable(value: str) -> str:
    """仅允许可原样写入 JSON、XLSX 和 PostgreSQL 的文本。"""
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", value):
        raise ValueError("文本含有无法导出的控制字符")
    return value


RecordID = Annotated[int, Field(gt=0, le=2147483647)]
Count = Annotated[int, Field(ge=0, le=2147483647)]
Clock = Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]
Name = Annotated[str, Field(min_length=1, max_length=255), AfterValidator(_printable)]
GroupName = Annotated[str, Field(max_length=50), AfterValidator(_printable)]


class ReportSlot(BaseModel):
    id: RecordID
    period_id: RecordID | None
    exam_date: str | None
    day_of_week: int = Field(ge=1, le=5)
    slot_code: Literal["T1", "T2", "T3", "T4"]
    start_time: Clock
    end_time: Clock

    @model_validator(mode="after")
    def validate_calendar(self):
        if self.exam_date is not None:
            day = date.fromisoformat(self.exam_date)
            if day.isoformat() != self.exam_date or day.isoweekday() != self.day_of_week:
                raise ValueError("日期和星期不一致")
        elif self.period_id is not None:
            raise ValueError("批次时段缺少日期")
        if self.start_time >= self.end_time:
            raise ValueError("时段起止时间无效")
        return self


class ReportClass(BaseModel):
    class_id: RecordID
    class_name: Name
    student_count: Count


class ReportRoom(BaseModel):
    classroom_id: RecordID
    classroom_name: Name
    capacity: Count
    total_students: Count
    classes: list[ReportClass]


class ReportPost(BaseModel):
    teacher_id: RecordID
    teacher_name: Name
    role: Literal["fixed", "patrol"]
    classroom_id: RecordID | None
    patrol_group_name: GroupName | None


class ReportExam(BaseModel):
    id: RecordID
    course_id: RecordID
    course_name: Name
    course_type: Literal["major", "public", "common"]
    exam_label: Literal["A", "B"] | None
    status: Literal["scheduled"]
    is_locked: bool
    time_slot: ReportSlot
    classrooms: list[ReportRoom]
    teachers: list[ReportPost]


class PatrolTeam(BaseModel):
    time_slot_id: RecordID
    teacher_ids: list[RecordID]
    teacher_names: list[Name]


class TeacherWorkload(BaseModel):
    teacher_id: RecordID
    teacher_name: Name
    fixed_count: Count
    patrol_count: Count
    total_slots: Count


class ScheduleReport(BaseModel):
    export_time: str
    version_id: RecordID | None
    version_status: Literal["draft", "archived", "published"] | None
    period_id: RecordID | None
    total_exams: int
    exams: list[ReportExam]
    patrol_teachers: list[PatrolTeam]
    teacher_workload: list[TeacherWorkload]


class ExportResponse(BaseModel):
    code: Literal[0]
    message: str
    data: ScheduleReport
