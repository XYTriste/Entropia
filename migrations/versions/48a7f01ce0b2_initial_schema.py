"""创建首次 Alembic 迁移之前的 16 张业务表。

冻结旧库的表、索引、外键和枚举，后续变更只追加迁移。
已经有版本记录的数据库会跳过本次建表。
"""

import sqlalchemy as sa
from alembic import context, op

revision = "48a7f01ce0b2"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not context.is_offline_mode():
        tables = set(sa.inspect(op.get_bind()).get_table_names()) - {"alembic_version"}
        if tables:
            raise RuntimeError(
                "数据库已有表，但没有迁移版本。请先运行 python scripts/init_db.py --check 核对结构。"
            )

    op.create_table(
        "audit_logs",
        sa.Column("action", sa.String(length=30), nullable=False, comment="操作类型"),
        sa.Column(
            "entity_type",
            sa.String(length=30),
            nullable=False,
            comment="被操作实体类型: exam / teacher / classroom 等",
        ),
        sa.Column("entity_id", sa.Integer(), nullable=False, comment="被操作实体ID"),
        sa.Column("old_value", sa.Text(), nullable=True, comment="变更前值 (JSON)"),
        sa.Column("new_value", sa.Text(), nullable=True, comment="变更后值 (JSON)"),
        sa.Column("reason", sa.String(length=255), nullable=True, comment="操作原因"),
        sa.Column("operator", sa.String(length=50), nullable=False, comment="操作人"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="操作时间"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.PrimaryKeyConstraint("id"),
        comment="审计日志表",
    )
    op.create_index(op.f("ix_audit_logs_action"), "audit_logs", ["action"], unique=False)
    op.create_index(op.f("ix_audit_logs_created_at"), "audit_logs", ["created_at"], unique=False)
    op.create_table(
        "classrooms",
        sa.Column("name", sa.String(length=50), nullable=False, comment="教室名称 (如 A-101)"),
        sa.Column("capacity", sa.Integer(), nullable=False, comment="容纳人数"),
        sa.Column(
            "room_type",
            sa.Enum("REGULAR", "LECTURE", name="classroom_type_enum"),
            nullable=False,
            comment="教室类型: regular(普通), lecture(阶梯)",
        ),
        sa.Column("building", sa.String(length=50), nullable=False, comment="所在教学楼"),
        sa.Column("floor", sa.Integer(), nullable=False, comment="所在楼层"),
        sa.Column("is_active", sa.Boolean(), nullable=False, comment="是否启用"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        comment="教室表",
    )
    op.create_table(
        "majors",
        sa.Column("name", sa.String(length=100), nullable=False, comment="专业名称"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.PrimaryKeyConstraint("id"),
        comment="专业表",
    )
    op.create_index(op.f("ix_majors_name"), "majors", ["name"], unique=True)
    op.create_table(
        "schedule_configs",
        sa.Column("id", sa.Integer(), nullable=False, comment="配置ID"),
        sa.Column("fixed_teachers_per_room", sa.Integer(), nullable=False, comment="每教室固定监考人数"),
        sa.Column(
            "patrol_teacher_count_per_slot_pair", sa.Integer(), nullable=False, comment="每时段对流动监考人数"
        ),
        sa.Column(
            "patrol_group_rules",
            sa.Text(),
            nullable=True,
            comment='流动监考分组规则JSON，例如: [{"group_name":"5-2及理东二","patterns":["5-2*","理东二"]},{"group_name":"5-3","patterns":["5-3*"]}]',
        ),
        sa.Column(
            "classroom_priority_rules",
            sa.Text(),
            nullable=True,
            comment='教室优先级规则JSON，例如: [{"priority":1,"patterns":["5-2*"]},{"priority":2,"patterns":["5-3*"]}]',
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.PrimaryKeyConstraint("id"),
        comment="排考配置表",
    )
    op.create_table(
        "schedule_versions",
        sa.Column("version_no", sa.String(length=30), nullable=False, comment="版本号"),
        sa.Column(
            "status",
            sa.Enum("DRAFT", "PUBLISHED", "ARCHIVED", name="version_status_enum"),
            nullable=False,
            comment="状态: draft(草稿), published(已发布), archived(已归档)",
        ),
        sa.Column("description", sa.String(length=255), nullable=True, comment="版本描述"),
        sa.Column("data_snapshot", sa.Text(), nullable=True, comment="排考快照 (JSON)"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.PrimaryKeyConstraint("id"),
        comment="排考版本表",
    )
    op.create_index(op.f("ix_schedule_versions_version_no"), "schedule_versions", ["version_no"], unique=True)
    op.create_table(
        "teachers",
        sa.Column("name", sa.String(length=50), nullable=False, comment="教师姓名"),
        sa.Column(
            "teacher_type",
            sa.Enum("FULL_TIME", "PART_TIME", name="teacher_type_enum"),
            nullable=False,
            comment="教师类型: full_time(专任), part_time(兼职)",
        ),
        sa.Column("max_slots", sa.Integer(), nullable=False, comment="最大监考场次上限"),
        sa.Column("current_slots", sa.Integer(), nullable=False, comment="当前已排监考场次"),
        sa.Column("is_active", sa.Boolean(), nullable=False, comment="是否启用"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.PrimaryKeyConstraint("id"),
        comment="教师表",
    )
    op.create_table(
        "time_slots",
        sa.Column("day_of_week", sa.Integer(), nullable=False, comment="星期几 (1=周一, ..., 5=周五)"),
        sa.Column("slot_code", sa.String(length=5), nullable=False, comment="时段编码 (T1, T2, T3, T4)"),
        sa.Column("start_time", sa.String(length=10), nullable=False, comment="开始时间 (如 08:30)"),
        sa.Column("end_time", sa.String(length=10), nullable=False, comment="结束时间 (如 10:10)"),
        sa.Column("is_continuous", sa.Boolean(), nullable=False, comment="是否与下一时段连续"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.PrimaryKeyConstraint("id"),
        comment="时段表",
    )
    op.create_index(op.f("ix_time_slots_day_of_week"), "time_slots", ["day_of_week"], unique=False)
    op.create_table(
        "classes",
        sa.Column("name", sa.String(length=50), nullable=False, comment="班级名称"),
        sa.Column("major_id", sa.Integer(), nullable=False, comment="所属专业ID"),
        sa.Column("grade", sa.Integer(), nullable=False, comment="年级 (如 2023)"),
        sa.Column("student_count", sa.Integer(), nullable=False, comment="学生人数"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(["major_id"], ["majors.id"], onupdate="CASCADE", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", "grade", name="uqx_class_name_grade"),
        comment="班级表",
    )
    op.create_index(op.f("ix_classes_major_id"), "classes", ["major_id"], unique=False)
    op.create_table(
        "courses",
        sa.Column("name", sa.String(length=100), nullable=False, comment="课程名称"),
        sa.Column(
            "course_type",
            sa.Enum("PUBLIC", "MAJOR", name="course_type_enum"),
            nullable=False,
            comment="课程类型: public(公共课), major(专业课)",
        ),
        sa.Column("needs_ab", sa.Boolean(), nullable=False, comment="是否需要分AB卷考试"),
        sa.Column(
            "dept_assigned_date",
            sa.Integer(),
            nullable=True,
            comment="公共课已分配日期 (1=周一, ..., 5=周五)",
        ),
        sa.Column("dept_assigned_time_slot_id", sa.Integer(), nullable=True, comment="公共课已分配时段ID"),
        sa.Column("is_active", sa.Boolean(), nullable=False, comment="是否启用"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(
            ["dept_assigned_time_slot_id"], ["time_slots.id"], onupdate="CASCADE", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        comment="课程表",
    )
    op.create_index(
        op.f("ix_courses_dept_assigned_time_slot_id"), "courses", ["dept_assigned_time_slot_id"], unique=False
    )
    op.create_table(
        "patrol_teachers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("time_slot_id", sa.Integer(), nullable=False, comment="时段ID"),
        sa.Column("teacher_id", sa.Integer(), nullable=False, comment="教师ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teachers.id"], onupdate="CASCADE", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["time_slot_id"], ["time_slots.id"], onupdate="CASCADE", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("time_slot_id", "teacher_id", name="uqx_patrol_teacher"),
        comment="时段流动监考教师表",
    )
    op.create_index(op.f("ix_patrol_teachers_teacher_id"), "patrol_teachers", ["teacher_id"], unique=False)
    op.create_index(
        op.f("ix_patrol_teachers_time_slot_id"), "patrol_teachers", ["time_slot_id"], unique=False
    )
    op.create_table(
        "course_classes",
        sa.Column("course_id", sa.Integer(), nullable=False, comment="课程ID"),
        sa.Column("class_id", sa.Integer(), nullable=False, comment="班级ID"),
        sa.Column("grade", sa.Integer(), nullable=False, comment="年级 (冗余用于联合唯一约束)"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(["class_id"], ["classes.id"], onupdate="CASCADE", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], onupdate="CASCADE", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("course_id", "class_id", "grade", name="uqx_course_class_grade"),
        comment="课程-班级关联表",
    )
    op.create_index(op.f("ix_course_classes_class_id"), "course_classes", ["class_id"], unique=False)
    op.create_index(op.f("ix_course_classes_course_id"), "course_classes", ["course_id"], unique=False)
    op.create_table(
        "exams",
        sa.Column("course_id", sa.Integer(), nullable=False, comment="所属课程ID"),
        sa.Column("time_slot_id", sa.Integer(), nullable=True, comment="分配时段ID"),
        sa.Column(
            "exam_label",
            sa.Enum("A", "B", name="exam_label_enum"),
            nullable=True,
            comment="考试标签: A(A卷), B(B卷)",
        ),
        sa.Column(
            "status",
            sa.Enum("PENDING", "SCHEDULED", "FAILED", name="exam_status_enum"),
            nullable=False,
            comment="考试状态: pending(待排), scheduled(已排), failed(失败)",
        ),
        sa.Column("is_locked", sa.Boolean(), nullable=False, comment="是否锁定 (防止自动调整)"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], onupdate="CASCADE", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["time_slot_id"], ["time_slots.id"], onupdate="CASCADE", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("course_id", "exam_label", name="uqx_exam_course_label"),
        comment="考试表",
    )
    op.create_index(op.f("ix_exams_course_id"), "exams", ["course_id"], unique=False)
    op.create_index(op.f("ix_exams_time_slot_id"), "exams", ["time_slot_id"], unique=False)
    op.create_table(
        "students",
        sa.Column("student_no", sa.String(length=30), nullable=False, comment="学号 (全局唯一)"),
        sa.Column("name", sa.String(length=50), nullable=False, comment="学生姓名"),
        sa.Column("class_id", sa.Integer(), nullable=False, comment="所属班级ID"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(["class_id"], ["classes.id"], onupdate="CASCADE", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        comment="学生表",
    )
    op.create_index(op.f("ix_students_class_id"), "students", ["class_id"], unique=False)
    op.create_index(op.f("ix_students_student_no"), "students", ["student_no"], unique=True)
    op.create_table(
        "exam_classrooms",
        sa.Column("exam_id", sa.Integer(), nullable=False, comment="考试ID"),
        sa.Column("classroom_id", sa.Integer(), nullable=False, comment="教室ID"),
        sa.Column("total_students", sa.Integer(), nullable=False, comment="该教室容纳的学生总数"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(["classroom_id"], ["classrooms.id"], onupdate="CASCADE", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], onupdate="CASCADE", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam_id", "classroom_id", name="uqx_exam_classroom"),
        comment="考试-教室关联表",
    )
    op.create_index(
        op.f("ix_exam_classrooms_classroom_id"), "exam_classrooms", ["classroom_id"], unique=False
    )
    op.create_index(op.f("ix_exam_classrooms_exam_id"), "exam_classrooms", ["exam_id"], unique=False)
    op.create_table(
        "exam_teachers",
        sa.Column("exam_id", sa.Integer(), nullable=False, comment="考试ID"),
        sa.Column("teacher_id", sa.Integer(), nullable=False, comment="教师ID"),
        sa.Column(
            "role",
            sa.Enum("FIXED", "PATROL", name="exam_teacher_role_enum"),
            nullable=False,
            comment="角色: fixed(固定监考), patrol(流动监考)",
        ),
        sa.Column("classroom_id", sa.Integer(), nullable=True, comment="固定监考的教室ID"),
        sa.Column("patrol_group_name", sa.String(length=50), nullable=True, comment="流动监考分组名称"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(["classroom_id"], ["classrooms.id"], onupdate="CASCADE", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], onupdate="CASCADE", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["teacher_id"], ["teachers.id"], onupdate="CASCADE", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam_id", "teacher_id", "role", name="uqx_exam_teacher_role"),
        comment="考试-监考教师关联表",
    )
    op.create_index(op.f("ix_exam_teachers_exam_id"), "exam_teachers", ["exam_id"], unique=False)
    op.create_index(op.f("ix_exam_teachers_teacher_id"), "exam_teachers", ["teacher_id"], unique=False)
    op.create_table(
        "exam_classroom_classes",
        sa.Column("exam_classroom_id", sa.Integer(), nullable=False, comment="考试-教室关联ID"),
        sa.Column("class_id", sa.Integer(), nullable=False, comment="班级ID"),
        sa.Column("student_count", sa.Integer(), nullable=False, comment="该班级在此教室的考生人数"),
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, comment="创建时间 (国内时区)"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, comment="更新时间 (国内时区)"),
        sa.ForeignKeyConstraint(["class_id"], ["classes.id"], onupdate="CASCADE", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["exam_classroom_id"], ["exam_classrooms.id"], onupdate="CASCADE", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("exam_classroom_id", "class_id", name="uqx_exam_classroom_class"),
        comment="考试-教室-班级关联表",
    )
    op.create_index(
        op.f("ix_exam_classroom_classes_class_id"), "exam_classroom_classes", ["class_id"], unique=False
    )
    op.create_index(
        op.f("ix_exam_classroom_classes_exam_classroom_id"),
        "exam_classroom_classes",
        ["exam_classroom_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("exam_classroom_classes")
    op.drop_table("exam_teachers")
    op.drop_table("exam_classrooms")
    op.drop_table("students")
    op.drop_table("exams")
    op.drop_table("course_classes")
    op.drop_table("patrol_teachers")
    op.drop_table("courses")
    op.drop_table("classes")
    op.drop_table("time_slots")
    op.drop_table("teachers")
    op.drop_table("schedule_versions")
    op.drop_table("schedule_configs")
    op.drop_table("majors")
    op.drop_table("classrooms")
    op.drop_table("audit_logs")
    # PostgreSQL 的枚举类型独立于表存在，删除表后再回收。
    sa.Enum(name="classroom_type_enum").drop(op.get_bind(), checkfirst=False)
    sa.Enum(name="course_type_enum").drop(op.get_bind(), checkfirst=False)
    sa.Enum(name="exam_label_enum").drop(op.get_bind(), checkfirst=False)
    sa.Enum(name="exam_status_enum").drop(op.get_bind(), checkfirst=False)
    sa.Enum(name="exam_teacher_role_enum").drop(op.get_bind(), checkfirst=False)
    sa.Enum(name="teacher_type_enum").drop(op.get_bind(), checkfirst=False)
    sa.Enum(name="version_status_enum").drop(op.get_bind(), checkfirst=False)
