"""持久化排考请求、执行进度及结果摘要。"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ScheduleTask(Base):
    """请求键保证同一账号重试时幂等，活动键在任务结束后释放。"""

    __tablename__ = "schedule_tasks"
    __table_args__ = (
        UniqueConstraint("job_id", name="uq_schedule_tasks_job_id"),
        UniqueConstraint("operator", "request_key", name="uq_schedule_tasks_operator_request"),
        UniqueConstraint("active_key", name="uq_schedule_tasks_active_key"),
        CheckConstraint("progress BETWEEN 0 AND 100", name="ck_schedule_tasks_progress"),
        Index("ix_schedule_tasks_status_id", "status", "id"),
        Index("ix_schedule_tasks_operator_id", "operator", "id"),
    )

    job_id: Mapped[str] = mapped_column(String(36))
    operator: Mapped[str] = mapped_column(String(128))
    request_key: Mapped[str | None] = mapped_column(String(80))
    active_key: Mapped[str | None] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON(none_as_null=True))
    input_hash: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32))
    stage: Mapped[str] = mapped_column(String(120))
    progress: Mapped[int] = mapped_column(Integer)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ScheduleRequest(Base):
    """不同页面同时提交相同任务时，保留每次提交的重试编号。"""

    __tablename__ = "schedule_task_requests"
    __table_args__ = (
        UniqueConstraint("operator", "request_key", name="uq_schedule_task_requests_owner_key"),
    )
    task_id: Mapped[int] = mapped_column(ForeignKey("schedule_tasks.id"))
    operator: Mapped[str] = mapped_column(String(128))
    request_key: Mapped[str] = mapped_column(String(80))
    request_hash: Mapped[str] = mapped_column(String(64))
