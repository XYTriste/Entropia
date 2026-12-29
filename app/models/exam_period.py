"""考试批次。批次日历与其生效版本共同确定现行考表。"""

from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ExamPeriod(Base):
    """同一批次拥有独立的发布指针和并发修订号。"""

    __tablename__ = "exam_periods"
    __table_args__ = (
        UniqueConstraint("start_date", name="uq_exam_periods_start_date"),
        CheckConstraint("weeks BETWEEN 1 AND 4", name="ck_exam_periods_weeks"),
        CheckConstraint("revision >= 0", name="ck_exam_periods_revision"),
    )

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    active_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("schedule_versions.id", name="fk_exam_periods_active_version_id", use_alter=True)
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
