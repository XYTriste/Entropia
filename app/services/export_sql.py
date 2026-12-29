"""生成供独立 PostgreSQL 数据库核对的明细脚本，不覆盖业务库或恢复版本历史。"""

from app.schemas.exports import ScheduleReport


def _value(value: str | int | bool | None) -> str:
    """固定标识符，仅序列化通过报表模型验证的标量。文本按 PostgreSQL 字面量编码。"""
    if value is None:
        return "NULL"
    if type(value) is bool:
        return "TRUE" if value else "FALSE"
    if type(value) is int:
        return str(value)
    text = value.replace("'", "''")
    if any(c in text for c in ("\\", "\r", "\n", "\t")):
        text = (
            text.replace("\\", "\\\\")
            .replace("\r", "\\r")
            .replace("\n", "\\n")
            .replace("\t", "\\t")
        )
        return f"E'{text}'"
    return f"'{text}'"


def _guard(lines: list[str], sql: str):
    # CHECK 失败会使整个 PostgreSQL 事务回滚，无需依赖客户端额外配置。
    lines.append(f"INSERT INTO pg_temp.entropia_target_check SELECT ({sql});")


def _check_target(lines: list[str], report: ScheduleReport):
    projections = (
        "exams",
        "exam_classrooms",
        "exam_classroom_classes",
        "exam_teachers",
        "patrol_teachers",
        "schedule_versions",
    )
    lines.append(
        "LOCK TABLE "
        + ", ".join(
            (
                *projections,
                "teachers",
                "exam_periods",
                "time_slots",
                "courses",
                "classes",
                "classrooms",
            )
        )
        + " IN SHARE ROW EXCLUSIVE MODE;"
    )
    lines.append(
        "CREATE TEMP TABLE entropia_target_check "
        "(ok boolean NOT NULL CONSTRAINT target_must_be_empty_and_compatible CHECK (ok)) ON COMMIT DROP;"
    )
    for table in projections:
        _guard(lines, f"NOT EXISTS (SELECT FROM {table})")
    _guard(lines, "NOT EXISTS (SELECT FROM teachers WHERE current_slots <> 0)")
    _guard(
        lines,
        "NOT EXISTS (SELECT FROM exam_periods WHERE revision <> 0 OR active_version_id IS NOT NULL)",
    )
    resources = {
        "courses": {e.course_id for e in report.exams},
        "classes": {c.class_id for e in report.exams for r in e.classrooms for c in r.classes},
        "classrooms": {r.classroom_id for e in report.exams for r in e.classrooms},
        "teachers": {t.teacher_id for e in report.exams for t in e.teachers},
    }
    for table, ids in resources.items():
        if ids:
            values = ", ".join(_value(v) for v in sorted(ids))
            _guard(lines, f"SELECT count(*) = {len(ids)} FROM {table} WHERE id IN ({values})")
    slots = {e.time_slot.id: e.time_slot for e in report.exams}
    for s in slots.values():
        _guard(
            lines,
            f"EXISTS (SELECT FROM time_slots WHERE id = {s.id} "
            f"AND period_id IS NOT DISTINCT FROM {_value(s.period_id)} "
            f"AND exam_date IS NOT DISTINCT FROM CAST({_value(s.exam_date)} AS date) "
            f"AND day_of_week = {s.day_of_week} AND slot_code = {_value(s.slot_code)} "
            f"AND start_time = {_value(s.start_time)} AND end_time = {_value(s.end_time)})",
        )


def render_sql(report: ScheduleReport) -> str:
    lines = [
        "-- 排考明细核对脚本，仅供预置匹配基础资料和时段的隔离 PostgreSQL 空考表使用。",
        "-- 不含基础资料、审计、版本历史和生效指针，不能替代数据库备份。",
        f"-- 导出时间 {report.export_time}，版本 {report.version_id or '现行表'}，批次 {report.period_id or '未绑定'}",
        "BEGIN;",
        "SET LOCAL standard_conforming_strings = on;",
    ]
    if report.exams:
        _check_target(lines, report)
    for exam in report.exams:
        lines.append(
            "INSERT INTO exams (id, course_id, time_slot_id, exam_label, status, is_locked, created_at, updated_at) "
            f"VALUES ({exam.id}, {exam.course_id}, {exam.time_slot.id}, {_value(exam.exam_label)}, "
            f"'SCHEDULED', {_value(exam.is_locked)}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);"
        )
        for room in exam.classrooms:
            lines.append(
                "INSERT INTO exam_classrooms (exam_id, classroom_id, total_students, created_at, updated_at) "
                f"VALUES ({exam.id}, {room.classroom_id}, {room.total_students}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);"
            )
            for group in room.classes:
                lines.append(
                    "INSERT INTO exam_classroom_classes (exam_classroom_id, class_id, student_count, created_at, updated_at) "
                    f"SELECT id, {group.class_id}, {group.student_count}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP "
                    f"FROM exam_classrooms WHERE exam_id = {exam.id} AND classroom_id = {room.classroom_id};"
                )
        for post in exam.teachers:
            lines.append(
                "INSERT INTO exam_teachers (exam_id, teacher_id, role, classroom_id, patrol_group_name, created_at, updated_at) "
                f"VALUES ({exam.id}, {post.teacher_id}, {_value(post.role.upper())}, {_value(post.classroom_id)}, "
                f"{_value(post.patrol_group_name)}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);"
            )
    for team in report.patrol_teachers:
        for tid in team.teacher_ids:
            lines.append(
                "INSERT INTO patrol_teachers (time_slot_id, teacher_id, created_at, updated_at) "
                f"VALUES ({team.time_slot_id}, {tid}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);"
            )
    for load in report.teacher_workload:
        if load.total_slots:
            lines.append(
                f"UPDATE teachers SET current_slots = {load.total_slots}, updated_at = CURRENT_TIMESTAMP "
                f"WHERE id = {load.teacher_id};"
            )
    if report.exams:
        lines.append(
            "SELECT setval(pg_get_serial_sequence('exams','id'), (SELECT MAX(id) FROM exams));"
        )
    lines.append("COMMIT;")
    return "\n".join(lines)
