"""新增排考任务表，保留已有批次、版本和考表。

Revision ID: 3c93963b39ea
Revises: 7e1f43d88b20
"""

import sqlalchemy as sa
from alembic import op


revision = "3c93963b39ea"
down_revision = "7e1f43d88b20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "schedule_tasks",
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("operator", sa.String(length=128), nullable=False),
        sa.Column("request_key", sa.String(length=80), nullable=True),
        sa.Column("active_key", sa.String(length=64), nullable=True),
        sa.Column("payload", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("stage", sa.String(length=120), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("result", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"
        ),
        sa.CheckConstraint("progress BETWEEN 0 AND 100", name="ck_schedule_tasks_progress"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("active_key", name="uq_schedule_tasks_active_key"),
        sa.UniqueConstraint("job_id", name="uq_schedule_tasks_job_id"),
        sa.UniqueConstraint("operator", "request_key", name="uq_schedule_tasks_operator_request"),
    )
    op.create_index(
        "ix_schedule_tasks_operator_id", "schedule_tasks", ["operator", "id"], unique=False
    )
    op.create_index("ix_schedule_tasks_status_id", "schedule_tasks", ["status", "id"], unique=False)
    op.create_table(
        "schedule_task_requests",
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("schedule_tasks.id"), nullable=False),
        sa.Column("operator", sa.String(length=128), nullable=False),
        sa.Column("request_key", sa.String(length=80), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, comment="主键ID"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"
        ),
        sa.UniqueConstraint("operator", "request_key", name="uq_schedule_task_requests_owner_key"),
    )


def downgrade() -> None:
    op.drop_table("schedule_task_requests")
    op.drop_index("ix_schedule_tasks_status_id", table_name="schedule_tasks")
    op.drop_index("ix_schedule_tasks_operator_id", table_name="schedule_tasks")
    op.drop_table("schedule_tasks")
