"""排考流程的响应契约。生成 OpenAPI 时保留未校验历史记录和空统计的可空语义。"""

from datetime import date
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel

from app.engine.validation import ValidationIssue
from app.schemas.time_slot import TimeSlotResponse

T = TypeVar("T")


class Result(BaseModel, Generic[T]):
    code: Literal[0]
    message: str
    data: T


class PeriodInfo(BaseModel):
    id: int
    start_date: date
    weeks: int
    active_version_id: int | None
    revision: int


class PeriodList(BaseModel):
    total: int
    items: list[PeriodInfo]


class DatedSlot(TimeSlotResponse):
    day_name: str


class SlotUsage(DatedSlot):
    exam_count: int
    patrol_count: int
    is_fully_occupied: bool


class SlotList(BaseModel, Generic[T]):
    period_id: int | None
    total: int
    items: list[T]


class ScheduleKPI(BaseModel):
    scheduled_exams: int
    pending_exams: int
    total_exam_sessions: int
    classroom_utilization: float | None
    assigned_teacher_slots: int
    teacher_assignment_rate: float | None
    conflict_count: int | None
    validation_status: Literal["passed", "unverified"]
    student_flow: int
    avg_classroom_load: float


class VersionSummary(BaseModel):
    id: int
    version_no: str
    status: Literal["draft", "published", "archived"]
    description: str | None
    created_at: str | None
    success: bool | None
    validation_status: Literal["passed", "failed", "unverified"]
    period_id: int | None
    parent_version_id: int | None
    operator: str | None
    reason: str | None
    kind: str | None
    base_revision: int | None
    revision: int
    active: bool
    block_reason: str | None
    adjustable: bool
    undoable: bool
    publishable: bool
    rollbackable: bool


class ScheduleValidation(BaseModel):
    valid: bool
    issues: list[ValidationIssue]


class VersionDetail(VersionSummary):
    validation: ScheduleValidation | None
    snapshot: dict[str, Any] | None


class VersionList(BaseModel):
    total: int
    revision: int
    active_version_id: int | None
    items: list[VersionSummary]


class VersionSwitch(BaseModel):
    version_id: int
    revision: int
    period_id: int
    parent_version_id: int | None
    operation_id: int
    replayed: bool


class JobResult(VersionSummary):
    validation: ScheduleValidation | None
    version_id: int
    exams_scheduled: int
    violations: list[str]
    solve_time: str


class ScheduleJob(BaseModel):
    job_id: str
    request_key: str | None
    status: Literal[
        "pending",
        "running",
        "failed",
        "completed",
        "completed_with_violations",
        "cancelled",
        "timed_out",
    ]
    stage: str
    progress: int
    period_id: int | None
    started_at: str | None
    finished_at: str | None
    created_at: str
    result: JobResult | None
    error: str | None = None


class ClearResult(BaseModel):
    cleared: dict[str, str]
    preserved: list[str]
