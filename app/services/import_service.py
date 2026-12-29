"""CSV 与 Excel 单表导入。所有入口都经由相同的预检与写入流程。"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Class, Classroom, Course, CourseClass, Student, Teacher
from app.services.import_pipeline import import_sheets
from app.services.import_reader import csv_sheet, workbook_sheets
from app.services.import_reports import ImportReport as ImportErrorReport
from app.services.import_templates import TEMPLATE_CONFIG, generate_excel_template
from app.services.time_slot_templates import TEMPLATE_KEYS, template_key_query

__all__ = [
    "ImportErrorReport",
    "TEMPLATE_CONFIG",
    "generate_excel_template",
    "import_excel",
    "import_teachers_csv",
    "import_classrooms_csv",
    "import_course_classes_csv",
    "import_students_csv",
    "import_courses_csv",
    "validate_all_data",
]


async def import_excel(
    db: AsyncSession, file_bytes: bytes, entity: str, *, dry_run: bool = False
) -> ImportErrorReport:
    return await import_sheets(db, workbook_sheets(file_bytes, entity), dry_run=dry_run)


async def import_teachers_csv(
    db: AsyncSession, csv_content: str, *, dry_run: bool = False
) -> ImportErrorReport:
    return await import_sheets(db, [csv_sheet(csv_content, "teachers")], dry_run=dry_run)


async def import_classrooms_csv(
    db: AsyncSession, csv_content: str, *, dry_run: bool = False
) -> ImportErrorReport:
    return await import_sheets(db, [csv_sheet(csv_content, "classrooms")], dry_run=dry_run)


async def import_students_csv(
    db: AsyncSession, csv_content: str, *, dry_run: bool = False
) -> ImportErrorReport:
    return await import_sheets(db, [csv_sheet(csv_content, "students")], dry_run=dry_run)


async def import_courses_csv(
    db: AsyncSession, csv_content: str, *, dry_run: bool = False
) -> ImportErrorReport:
    return await import_sheets(db, [csv_sheet(csv_content, "courses")], dry_run=dry_run)


async def import_course_classes_csv(
    db: AsyncSession, csv_content: str, *, dry_run: bool = False
) -> ImportErrorReport:
    return await import_sheets(db, [csv_sheet(csv_content, "course-classes")], dry_run=dry_run)


async def validate_all_data(db: AsyncSession) -> dict[str, Any]:
    """校验全部数据的完整性与一致性

    返回校验报告，包含错误和警告。
    """
    errors: list[str] = []
    warnings: list[str] = []

    # 仅查询必要列，避免读取 ORM 关联时加载整批学生和排考数据。
    teachers = (await db.execute(select(Teacher.teacher_type, Teacher.max_slots))).all()
    if not teachers:
        errors.append("教师表为空，请先导入教师数据")
    else:
        part_time_total = sum(t.max_slots for t in teachers if t.teacher_type == "part_time")
        if part_time_total < 60:
            warnings.append(f"兼职教师总场次容量为{part_time_total}，建议≥60人次")

    rooms = (await db.execute(select(Classroom.capacity, Classroom.is_active))).all()
    if not rooms:
        errors.append("教室表为空，请先导入教室数据")
    elif not any(c.is_active and c.capacity > 0 for c in rooms):
        errors.append("没有启用的教室")

    if not await db.scalar(select(select(Class.id).exists())):
        errors.append("班级表为空，请先导入班级数据")
    if not await db.scalar(select(select(Student.id).exists())):
        warnings.append("学生表为空，如需要学生明细请导入")

    courses = (await db.execute(select(Course.id, Course.name))).all()
    if not courses:
        errors.append("课程表为空，请先导入课程数据")
    else:
        linked = set(await db.scalars(select(CourseClass.course_id).distinct()))
        for c in courses:
            if c.id not in linked:
                warnings.append(f"课程 '{c.name}' 没有关联任何班级")

    # 检查时段表是否已初始化
    templates = (await db.execute(template_key_query())).all()
    if not templates:
        warnings.append("时段表为空或没有周模板，请核对并补齐时段模板")
    elif len(templates) != len(TEMPLATE_KEYS) or set(templates) != TEMPLATE_KEYS:
        warnings.append("时段模板缺失、重复或编码不正确，请核对周一至周五 T1–T4")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }
