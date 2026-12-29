"""按依赖顺序预检整批输入。所有表都通过后才将记录交给当前数据库事务。"""

import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Base,
    Class,
    Classroom,
    Course,
    CourseClass,
    Major,
    Student,
    Teacher,
    TimeSlot,
)
from app.models.classroom import ClassroomType
from app.models.course import CourseType
from app.models.teacher import TeacherType
from app.services.data_guard import guard_template_change
from app.services.import_reader import Sheet, report_for
from app.services.import_reports import ImportReport
from app.utils.validators import validate_slot_code, validate_student_no, validate_time_format


@dataclass
class Row:
    sheet: Sheet
    number: int
    data: dict[str, str]
    invalid: bool = False

    def error(self, key, message):
        self.sheet.error(message, self.number, key)
        self.invalid = True

    def text(self, key, label, limit=50, *, required=True):
        value = self.data.get(key, "")
        if required and not value:
            self.error(key, f"{label}为空")
        elif len(value) > limit:
            self.error(key, f"{label}过长，最多 {limit} 个字符")
        elif "\x00" in value:
            self.error(key, f"{label}包含无效字符")
        return value

    def number_field(self, key, label, minimum=0, maximum=2147483647, *, default=None):
        value = self.data.get(key, "")
        if not value and default is not None:
            return default
        if not re.fullmatch(r"-?[0-9]{1,10}", value):
            self.error(key, f"{label}必须是整数")
            return None
        n = int(value)
        if n < minimum or n > maximum:
            msg = (
                f"{label}不能为负数"
                if n < 0 and minimum == 0
                else f"{label}范围为 {minimum} 至 {maximum}"
            )
            self.error(key, msg)
            return None
        return n

    def choice(self, key, label, enum):
        try:
            return enum(self.data[key])
        except ValueError:
            self.error(key, f"{label}必须是 " + " 或 ".join(e.value for e in enum))
            return None

    def flag(self, key, label, *, default=None):
        value = self.data.get(key, "").lower()
        if not value and default is not None:
            return default
        if value in ("true", "yes", "1"):
            return True
        if value in ("false", "no", "0"):
            return False
        self.error(key, f"{label}必须是 true、false、1 或 0")
        return None

    def grade(self):
        return self.number_field("grade", "年级", 1, 4)


@dataclass
class Pending:
    """外键可指向数据库已有的 ID，或本批中尚未分配 ID 的新对象。"""

    record: Base
    refs: dict[str, int | Base] = field(default_factory=dict)

    def resolve(self):
        for key, ref in self.refs.items():
            setattr(self.record, key, ref if isinstance(ref, int) else ref.id)
        return self.record


def _index(rows):
    """显式标记去除首尾空格后有歧义的名称，禁止按查询顺序任选一条。"""
    result = {}
    for pk, name, *other in rows:
        key = (name.strip(), *other)
        result[key] = pk if key not in result else None
    return result


def _lookup(row, field_name, label, index, *key):
    if not all(key):
        return None
    if key not in index:
        row.error(field_name, f"{label} '{key[0]}' 不存在")
    elif index[key] is None:
        row.error(field_name, f"{label} '{key[0]}' 有重名，无法确定唯一记录")
    return index.get(key)


def _unique(row, index, record, *key):
    if key in index:
        row.error("name", f"'{key[0]}' 已存在或在文件内重复")
    elif not row.invalid:
        index[key] = record


class Catalog:
    """一次读取所需的现有键。校验通过的行加入索引，使后续工作表可引用。"""

    async def load(self, db, entities):
        if entities & {"majors", "classes"}:
            rows = (await db.execute(select(Major.id, Major.name))).all()
            self.major_ids = {pk for pk, _ in rows}
            self.majors = _index(rows)
        if entities & {"classes", "students", "course-classes"}:
            self.classes = _index(await db.execute(select(Class.id, Class.name, Class.grade)))
        if entities & {"courses", "course-classes"}:
            self.courses = _index(await db.execute(select(Course.id, Course.name)))
        if "students" in entities:
            self.numbers = {s.strip() for s in await db.scalars(select(Student.student_no))}
        if "teachers" in entities:
            self.teachers = {s.strip() for s in await db.scalars(select(Teacher.name))}
        if "classrooms" in entities:
            self.rooms = _index(await db.execute(select(Classroom.id, Classroom.name)))
        if "course-classes" in entities:
            self.links = set(
                await db.execute(
                    select(CourseClass.course_id, CourseClass.class_id, CourseClass.grade)
                )
            )
        if entities & {"courses", "time-slots"}:
            slots = await db.execute(
                select(
                    TimeSlot.id,
                    TimeSlot.day_of_week,
                    TimeSlot.slot_code,
                    TimeSlot.is_continuous,
                    TimeSlot.exam_date,
                    TimeSlot.period_id,
                    TimeSlot.start_time,
                    TimeSlot.end_time,
                )
            )
            self.slots = {s.id: s for s in slots}
            self.templates = {
                (s.day_of_week, s.slot_code): s for s in self.slots.values() if s.exam_date is None
            }

    def major(self, row):
        item = Major(name=row.text("name", "专业名称", 100))
        _unique(row, self.majors, item, item.name)
        return Pending(item)

    def teacher(self, row):
        item = Teacher(
            name=row.text("name", "教师姓名"),
            teacher_type=row.choice("teacher_type", "教师类型", TeacherType),
            max_slots=row.number_field("max_slots", "最大场次"),
        )
        if not row.invalid:
            if item.name in self.teachers:
                row.sheet.warnings.append(
                    f"第{row.number}行: 教师 '{item.name}' 重名，将作为另一位教师新增"
                )
            self.teachers.add(item.name)
        return Pending(item)

    def classroom(self, row):
        item = Classroom(
            name=row.text("name", "教室名称"),
            capacity=row.number_field("capacity", "容量", 1),
            room_type=row.choice("room_type", "教室类型", ClassroomType),
            building=row.text("building", "教学楼", required=False),
            floor=row.number_field("floor", "楼层", 1, 20, default=1),
        )
        _unique(row, self.rooms, item, item.name)
        return Pending(item)

    def group(self, row):
        item = Class(
            name=row.text("name", "班级名称"),
            grade=row.grade(),
            student_count=row.number_field("student_count", "学生人数", default=0),
        )
        major = None
        if row.data.get("major_name") or (
            "major_name" in row.data and not row.data.get("major_id")
        ):
            name = row.text("major_name", "所属专业名称", 100)
            major = _lookup(row, "major_name", "专业", self.majors, name)
        if row.data.get("major_id") or "major_name" not in row.data:
            pk = row.number_field("major_id", "专业编号", 1)
            if pk is not None:
                if pk not in self.major_ids:
                    row.error("major_id", f"专业编号 '{pk}' 不存在")
                elif major is not None and major != pk:
                    row.error("major_id", "专业编号与专业名称不一致")
                major = pk
        _unique(row, self.classes, item, item.name, item.grade)
        return Pending(item, {"major_id": major})

    def student(self, row):
        number = row.text("student_no", "学号", 20)
        if not row.invalid and not validate_student_no(number):
            row.error("student_no", "学号格式应为 6 至 20 位数字或字母")
        elif number in self.numbers:
            row.error("student_no", f"学号 '{number}' 已存在")
        item = Student(name=row.text("name", "学生姓名"), student_no=number)
        group = _lookup(
            row, "class_name", "班级", self.classes, row.text("class_name", "班级名称"), row.grade()
        )
        if not row.invalid:
            self.numbers.add(number)
        return Pending(item, {"class_id": group})

    def course(self, row):
        item = Course(
            name=row.text("name", "课程名称", 100),
            course_type=row.choice("course_type", "课程类型", CourseType),
            needs_ab=row.flag("needs_ab", "AB卷标记"),
        )
        date_key = "dept_assigned_date"
        slot_key = "dept_assigned_time_slot_id"
        if item.course_type == CourseType.PUBLIC:
            day = row.number_field(date_key, "公共课指定星期", 1, 5)
            if day is not None:
                pk = row.number_field(slot_key, "公共课指定时段编号", 1)
                if pk is not None:
                    slot = self.slots.get(pk)
                    if slot is None:
                        row.error(slot_key, f"时段编号 '{pk}' 不存在，请先初始化时段并核对编号")
                    elif slot.day_of_week != day:
                        row.error(slot_key, "指定时段与指定星期不一致")
                    elif item.needs_ab and not self._has_pair(slot):
                        row.error(slot_key, "AB卷须从同日连续时段 T1/T2 或 T3/T4 的第一场开始")
                    item.dept_assigned_date = day
                    item.dept_assigned_time_slot_id = pk
        elif item.course_type == CourseType.MAJOR:
            for key in (date_key, slot_key):
                if row.data.get(key):
                    row.error(key, "专业课的指定日期和时段应留空")
        _unique(row, self.courses, item, item.name)
        return Pending(item)

    def _has_pair(self, slot):
        nxt = {"T1": "T2", "T3": "T4"}.get(slot.slot_code)
        return (
            nxt
            and slot.is_continuous
            and any(
                s.slot_code == nxt
                and s.day_of_week == slot.day_of_week
                and s.period_id == slot.period_id
                and s.exam_date == slot.exam_date
                and slot.end_time <= s.start_time
                for s in self.slots.values()
            )
        )

    def link(self, row):
        grade = row.grade()
        course = _lookup(
            row, "course_name", "课程", self.courses, row.text("course_name", "课程名称", 100)
        )
        group = _lookup(
            row, "class_name", "班级", self.classes, row.text("class_name", "班级名称"), grade
        )
        key = (course, group, grade)
        if not row.invalid:
            if key in self.links:
                row.sheet.warnings.append(f"第{row.number}行: 关联重复，已跳过")
                return None
            self.links.add(key)
        return Pending(CourseClass(grade=grade), {"course_id": course, "class_id": group})

    def time_slot(self, row):
        day = row.number_field("day_of_week", "星期", 1, 5)
        code = row.data["slot_code"].upper()
        if not validate_slot_code(code):
            row.error("slot_code", "时段编码必须为 T1、T2、T3 或 T4")
        elif (day, code) in self.templates:
            row.error("slot_code", "该星期和时段编码已存在")
        for key in ("start_time", "end_time"):
            if not validate_time_format(row.data[key]):
                row.error(key, "时间格式必须是 HH:MM")
        item = TimeSlot(
            day_of_week=day,
            slot_code=code,
            start_time=row.data["start_time"],
            end_time=row.data["end_time"],
            is_continuous=row.flag("is_continuous", "连续标记", default=code in ("T1", "T3")),
        )
        if not row.invalid:
            if item.start_time >= item.end_time:
                row.error("end_time", "结束时间必须晚于开始时间")
            elif any(
                d == day
                and (
                    (k < code and s.end_time > item.start_time)
                    or (k > code and s.start_time < item.end_time)
                )
                for (d, k), s in self.templates.items()
            ):
                row.error("start_time", "同日时段顺序错误或时间重叠")
            else:
                self.templates[day, code] = item
        return Pending(item)


_HANDLERS = {
    "majors": Catalog.major,
    "teachers": Catalog.teacher,
    "classrooms": Catalog.classroom,
    "classes": Catalog.group,
    "students": Catalog.student,
    "courses": Catalog.course,
    "course-classes": Catalog.link,
    "time-slots": Catalog.time_slot,
}


def _stage(catalog: Catalog, sheet: Sheet):
    pending = []
    invalid = {issue.row for issue in sheet.issues}
    if None in invalid or 1 in invalid:
        return pending
    for number, values in sheet.rows:
        if number in invalid:
            continue
        row = Row(sheet, number, values)
        entry = _HANDLERS[sheet.entity](catalog, row)
        if entry is not None and not row.invalid:
            pending.append((number, entry))
    sheet.valid_count = len(pending)
    if sheet.entity == "teachers":
        total = sum(
            e.record.max_slots for _, e in pending if e.record.teacher_type == TeacherType.PART_TIME
        )
        if 0 < total < 60:
            sheet.warnings.append(f"兼职教师总场次容量为{total}，建议≥60人次")
    return pending


async def import_sheets(db: AsyncSession, sheets: list[Sheet], *, dry_run: bool) -> ImportReport:
    """预检与正式提交使用相同规则。只在无错误时执行写入，最终提交由 get_db 负责。"""
    entities = {s.entity for s in sheets}
    if "time-slots" in entities:
        await guard_template_change(db)
    catalog = Catalog()
    await catalog.load(db, entities)
    batches = [(sheet, _stage(catalog, sheet)) for sheet in sheets]
    if dry_run or any(s.issues for s in sheets):
        return report_for(sheets, dry_run)

    for sheet, pending in batches:
        if not pending:
            continue
        try:
            db.add_all([entry.resolve() for _, entry in pending])
            # 仅为后续表取得真实 ID，不分表提交。
            await db.flush()
        except (SQLAlchemyError, RuntimeError):
            await db.rollback()
            line = pending[0][0] if len(pending) == 1 else None
            sheet.error("数据库写入失败，整批已回滚，请核对重复项和引用关系", line)
            break
    return report_for(sheets, dry_run)
