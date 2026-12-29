"""新增考试批次与版本来源，仅归属完整的旧日期日历。

Revision ID: 7e1f43d88b20
Revises: a3957421712f
"""

import sqlalchemy as sa
from alembic import op

revision = "7e1f43d88b20"
down_revision = "a3957421712f"
branch_labels = None
depends_on = None


def _add_reference(table, column, target):
    name = f"fk_{table}_{column}"
    if op.get_context().dialect.name == "sqlite":
        # SQLite 不能单独 ADD CONSTRAINT。直接增加可空引用，避免重建被考试等表引用的时段表。
        op.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} INTEGER "
            f"CONSTRAINT {name} REFERENCES {target}(id)"
        )
    else:
        op.add_column(
            table,
            sa.Column(
                column, sa.Integer(), sa.ForeignKey(f"{target}.id", name=name), nullable=True
            ),
        )


def _bind_complete_calendar():
    """已有日期时段必须整体组成一个连续的 1–4 周日历，不补猜批次边界。"""
    if op.get_context().dialect.name == "sqlite":
        weekday = "CAST(strftime('%w', exam_date) AS INTEGER)"
        first_weekday = "CAST(strftime('%w', first_day) AS INTEGER)"
        span = "julianday(last_day) - julianday(first_day)"
        valid_time = (
            "start_time GLOB '[0-2][0-9]:[0-5][0-9]' AND start_time < '24:00' "
            "AND end_time GLOB '[0-2][0-9]:[0-5][0-9]' AND end_time < '24:00'"
        )
    else:
        weekday = "EXTRACT(ISODOW FROM exam_date)"
        first_weekday = "EXTRACT(ISODOW FROM first_day)"
        span = "last_day - first_day"
        valid_time = (
            "start_time ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$' "
            "AND end_time ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$'"
        )
    # 同一 SQL 路径支持在线升级和 PostgreSQL 离线脚本，日期覆盖、星期、节次和时间都要吻合。
    op.execute(
        f"""
        WITH dated AS (
            SELECT exam_date, day_of_week, slot_code, start_time, end_time,
                   LAG(end_time) OVER (PARTITION BY exam_date ORDER BY slot_code) AS prev_end
            FROM time_slots
            WHERE exam_date IS NOT NULL
        ), daily AS (
            SELECT exam_date, COUNT(*) AS total,
                   COUNT(DISTINCT CASE
                       WHEN slot_code IN ('T1', 'T2', 'T3', 'T4')
                        AND day_of_week BETWEEN 1 AND 5
                        AND day_of_week = {weekday}
                        AND {valid_time}
                        AND start_time < end_time
                        AND (prev_end IS NULL OR prev_end <= start_time)
                       THEN slot_code END) AS valid_codes
            FROM dated
            GROUP BY exam_date
        ), calendar AS (
            SELECT MIN(exam_date) AS first_day, MAX(exam_date) AS last_day, COUNT(*) AS num_days
            FROM daily
            HAVING MIN(valid_codes) = 4 AND MAX(total) = 4
        )
        INSERT INTO exam_periods (start_date, weeks, revision, created_at, updated_at)
        SELECT first_day, CAST(num_days / 5 AS INTEGER), 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        FROM calendar
        WHERE num_days IN (5, 10, 15, 20)
          AND {first_weekday} = 1
          AND {span} = (num_days / 5) * 7 - 3
        """
    )
    op.execute(
        """
        UPDATE time_slots SET period_id = (SELECT id FROM exam_periods)
        WHERE exam_date IS NOT NULL AND EXISTS (SELECT 1 FROM exam_periods)
        """
    )


def upgrade() -> None:
    op.create_table(
        "exam_periods",
        sa.Column("id", sa.Integer(), primary_key=True, comment="主键ID"),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("weeks", sa.Integer(), nullable=False),
        sa.Column("active_version_id", sa.Integer(), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"
        ),
        sa.ForeignKeyConstraint(
            ["active_version_id"],
            ["schedule_versions.id"],
            name="fk_exam_periods_active_version_id",
        ),
        sa.UniqueConstraint("start_date", name="uq_exam_periods_start_date"),
        sa.CheckConstraint("weeks BETWEEN 1 AND 4", name="ck_exam_periods_weeks"),
        sa.CheckConstraint("revision >= 0", name="ck_exam_periods_revision"),
    )
    _add_reference("time_slots", "period_id", "exam_periods")
    op.create_index(
        "ix_time_slots_period_date_code",
        "time_slots",
        ["period_id", "exam_date", "slot_code"],
        unique=True,
    )
    _add_reference("schedule_versions", "period_id", "exam_periods")
    _add_reference("schedule_versions", "parent_version_id", "schedule_versions")
    for name in ("period_id", "parent_version_id"):
        op.create_index(f"ix_schedule_versions_{name}", "schedule_versions", [name])
    # 旧版本保持原状态和原快照，不推断来源、操作者、输入快照或当前生效版本。
    op.add_column("schedule_versions", sa.Column("base_revision", sa.Integer()))
    op.add_column("schedule_versions", sa.Column("operator", sa.String(50)))
    op.add_column("schedule_versions", sa.Column("reason", sa.Text()))
    op.add_column("schedule_versions", sa.Column("kind", sa.String(32)))
    op.add_column("schedule_versions", sa.Column("inputs_snapshot", sa.Text()))
    _bind_complete_calendar()


def downgrade() -> None:
    for name in ("inputs_snapshot", "kind", "reason", "operator", "base_revision"):
        op.drop_column("schedule_versions", name)
    for name in ("parent_version_id", "period_id"):
        op.drop_index(f"ix_schedule_versions_{name}", table_name="schedule_versions")
        op.drop_column("schedule_versions", name)
    op.drop_index("ix_time_slots_period_date_code", table_name="time_slots")
    op.drop_column("time_slots", "period_id")
    op.drop_table("exam_periods")
