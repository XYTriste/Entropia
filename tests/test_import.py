"""CSV 与 Excel 导入。通过数据库查询核对计数、关联和错误时的写入范围。"""

import csv
from io import BytesIO, StringIO

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import Class, Classroom, Course, CourseClass, Major, Student, Teacher
from app.services.import_service import (
    ImportErrorReport,
    import_classrooms_csv,
    import_course_classes_csv,
    import_courses_csv,
    import_students_csv,
    import_teachers_csv,
    validate_all_data,
)

TEACHERS = ("name", "teacher_type", "max_slots")
CLASSROOMS = ("name", "capacity", "room_type", "building", "floor")
STUDENTS = ("student_no", "name", "class_name", "grade")
COURSES = ("name", "course_type", "needs_ab", "dept_assigned_date", "dept_assigned_time_slot_id")
LINKS = ("course_name", "class_name", "grade")
API = "/api/import-export"


def csv_text(headers, *rows):
    """服务接收已解码的文本，文件上传时才需要转成字节。"""
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue()


def workbook_bytes(workbook):
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


async def count_rows(db, model):
    return await db.scalar(select(func.count()).select_from(model))


@pytest.fixture
async def class_pair(db_session):
    """同名不同年级，避免只按班名查询也能通过测试。"""
    major = Major(name="数学")
    groups = [Class(name="一班", grade=g, major=major, student_count=20) for g in (1, 2)]
    db_session.add_all(groups)
    await db_session.flush()
    return groups


@pytest.fixture
async def course(db_session):
    item = Course(name="数据结构")
    db_session.add(item)
    await db_session.flush()
    return item


class TestTeacherImport:
    async def test_import_teachers_normal(self, db_session):
        data = csv_text(
            TEACHERS,
            ("教师A", "full_time", 5),
            ("教师B", "part_time", 3),
            ("教师C", "full_time", 4),
        )
        result = await import_teachers_csv(db_session, data)
        assert result.success_count == 3
        assert result.error_count == 0
        rows = await db_session.execute(
            select(Teacher.name, Teacher.teacher_type, Teacher.max_slots).order_by(Teacher.name)
        )
        assert rows.all() == [
            ("教师A", "full_time", 5),
            ("教师B", "part_time", 3),
            ("教师C", "full_time", 4),
        ]

    async def test_import_teachers_duplicate(self, db_session):
        """不同教师允许重名。"""
        data = csv_text(TEACHERS, ("教师A", "full_time", 5), ("教师A", "part_time", 3))
        result = await import_teachers_csv(db_session, data)
        assert result.success_count == 2
        assert await count_rows(db_session, Teacher) == 2

    @pytest.mark.parametrize(
        ("data", "message"),
        [
            ("", "缺少表头"),
            (csv_text(TEACHERS), "文件为空"),
            (csv_text(("name",), ("教师A",)), "缺少必要列"),
            (csv_text(TEACHERS, ("教师A", "invalid", 5)), "教师类型"),
            (csv_text(TEACHERS, ("教师A", "full_time", -1)), "负数"),
            (csv_text(TEACHERS, ("教师A", "full_time", "五")), "整数"),
            (csv_text(TEACHERS, ("", "full_time", 5)), "教师姓名为空"),
        ],
    )
    async def test_invalid_teacher_input(self, db_session, data, message):
        result = await import_teachers_csv(db_session, data)
        assert result.success_count == 0
        assert result.error_count == 1
        assert message in result.errors[0]
        assert await count_rows(db_session, Teacher) == 0

    async def test_import_teachers_large_batch(self, db_session):
        rows = [(f"教师{i:03d}", "full_time", 5 + i % 3) for i in range(100)]
        result = await import_teachers_csv(db_session, csv_text(TEACHERS, *rows))
        assert result.success_count == await count_rows(db_session, Teacher) == 100

    @pytest.mark.parametrize("capacity", [1, 59, 60])
    async def test_import_part_time_warning(self, db_session, capacity):
        data = csv_text(TEACHERS, ("兼职教师", "part_time", capacity))
        result = await import_teachers_csv(db_session, data)
        assert result.success_count == 1
        if capacity < 60:
            assert len(result.warnings) == 1
            assert f"容量为{capacity}" in result.warnings[0]
            assert "60" in result.warnings[0]
        else:
            assert result.warnings == []


class TestClassroomImport:
    async def test_import_classrooms_normal(self, db_session):
        data = csv_text(
            CLASSROOMS,
            ("A-101", 80, "regular", "A楼", 1),
            ("B-201", 120, "lecture", "B楼", 2),
        )
        result = await import_classrooms_csv(db_session, data)
        assert result.success_count == 2
        rows = await db_session.execute(
            select(
                Classroom.name, Classroom.capacity, Classroom.room_type, Classroom.floor
            ).order_by(Classroom.name)
        )
        assert rows.all() == [("A-101", 80, "regular", 1), ("B-201", 120, "lecture", 2)]

    @pytest.mark.parametrize("capacity", [0, -1, "很多"])
    async def test_import_classrooms_invalid_capacity(self, db_session, capacity):
        data = csv_text(CLASSROOMS, ("A-101", capacity, "regular", "A楼", 1))
        result = await import_classrooms_csv(db_session, data)
        assert result.error_count == 1
        assert "容量" in result.errors[0]
        assert await count_rows(db_session, Classroom) == 0

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="同名教室在 flush 时触发唯一约束，尚未转换成导入报告",
    )
    async def test_import_classrooms_duplicate_name(self, db_session):
        data = csv_text(
            CLASSROOMS,
            ("A-101", 80, "regular", "A楼", 1),
            ("A-101", 100, "regular", "A楼", 2),
        )
        try:
            result = await import_classrooms_csv(db_session, data)
        except IntegrityError as exc:
            if "UNIQUE constraint failed: classrooms.name" in str(exc.orig):
                pytest.fail("同名教室应返回带行号的错误报告")
            raise
        assert result.error_count == 1
        assert "A-101" in result.errors[0] and "第3行" in result.errors[0]
        assert result.success_count == await count_rows(db_session, Classroom) == 0

    async def test_import_classrooms_empty(self, db_session):
        result = await import_classrooms_csv(db_session, csv_text(CLASSROOMS))
        assert result.success_count == 0
        assert result.error_count == 1
        assert "文件为空" in result.errors[0]


class TestStudentImport:
    async def test_import_students_normal(self, db_session, class_pair):
        data = csv_text(STUDENTS, ("000001", "张三", "一班", 1), ("000002", "李四", "一班", 2))
        result = await import_students_csv(db_session, data)
        assert result.success_count == 2
        rows = await db_session.execute(
            select(Student.student_no, Student.class_id).order_by(Student.student_no)
        )
        assert rows.all() == [("000001", class_pair[0].id), ("000002", class_pair[1].id)]

    async def test_import_students_duplicate_no(self, db_session, class_pair):
        data = csv_text(STUDENTS, ("000001", "张三", "一班", 1), ("000001", "李四", "一班", 2))
        result = await import_students_csv(db_session, data)
        assert result.success_count == 0
        assert result.error_count == 1
        assert "第3行" in result.errors[0] and "000001" in result.errors[0]
        assert await count_rows(db_session, Student) == 0

    @pytest.mark.parametrize(
        ("row", "message"),
        [
            (("000001", "张三", "不存在的班", 1), "不存在的班"),
            (("000001", "张三", "一班", 3), "不存在"),
            (("000001", "张三", "一班", 5), "年级范围"),
            (("", "张三", "一班", 1), "学号为空"),
            (("ABC", "张三", "一班", 1), "学号格式"),
            (("000002", "", "一班", 1), "姓名为空"),
        ],
    )
    async def test_invalid_students(self, db_session, class_pair, row, message):
        result = await import_students_csv(db_session, csv_text(STUDENTS, row))
        assert result.error_count == 1
        assert message in result.errors[0]
        assert await count_rows(db_session, Student) == 0

    async def test_partial_failure_rollback(self, db_session, class_pair):
        """混合有效行和库内重复学号，整批拒绝且保留原记录。"""
        existing = Student(student_no="000001", name="原记录", class_id=class_pair[0].id)
        db_session.add(existing)
        await db_session.flush()
        data = csv_text(
            STUDENTS,
            ("000002", "张三", "一班", 1),
            ("000003", "李四", "一班", 2),
            ("000001", "重复", "一班", 2),
        )
        result = await import_students_csv(db_session, data)
        assert (result.success_count, result.error_count) == (0, 1)
        assert "第4行" in result.errors[0] and "已存在" in result.errors[0]
        rows = await db_session.execute(select(Student.student_no, Student.name, Student.class_id))
        assert rows.all() == [("000001", "原记录", class_pair[0].id)]


class TestCourseImport:
    async def test_import_courses_normal(self, db_session, sample_time_slots):
        slot = sample_time_slots[0]
        data = csv_text(
            COURSES,
            ("高等数学", "public", "false", slot.day_of_week, slot.id),
            ("数据结构", "major", "true", "", ""),
            ("操作系统", "major", "false", "", ""),
        )
        result = await import_courses_csv(db_session, data)
        assert result.success_count == 3
        courses = {c.name: c for c in await db_session.scalars(select(Course))}
        assert courses["高等数学"].dept_assigned_time_slot_id == slot.id
        assert courses["数据结构"].needs_ab is True
        assert courses["操作系统"].needs_ab is False

    @pytest.mark.parametrize(
        ("row", "message"),
        [
            (("无效课程", "invalid", "false", "", ""), "课程类型"),
            (("", "major", "false", "", ""), "课程名称为空"),
            (("高等数学", "public", "true", "", ""), "dept_assigned_date"),
            (("高等数学", "public", "true", 1, ""), "dept_assigned_time_slot_id"),
            (("数据结构", "major", "AB", "", ""), "AB卷"),
        ],
    )
    async def test_invalid_course(self, db_session, row, message):
        result = await import_courses_csv(db_session, csv_text(COURSES, row))
        assert result.error_count == 1
        assert message in result.errors[0]
        assert await count_rows(db_session, Course) == 0

    async def test_duplicate_course_in_file(self, db_session):
        data = csv_text(
            COURSES, ("课程甲", "major", "true", "", ""), (" 课程甲 ", "major", "false", "", "")
        )
        result = await import_courses_csv(db_session, data)
        assert (result.success_count, result.error_count) == (0, 1)
        assert "课程甲" in result.errors[0] and "第3行" in result.errors[0]
        assert await count_rows(db_session, Course) == 0

    async def test_duplicate_course_in_database(self, db_session, course):
        data = csv_text(
            COURSES, ("课程乙", "major", "true", "", ""), (course.name, "major", "true", "", "")
        )
        result = await import_courses_csv(db_session, data)
        assert (result.success_count, result.error_count) == (0, 1)
        assert "已存在" in result.errors[0] and course.name in result.errors[0]
        assert (await db_session.scalars(select(Course.name))).all() == [course.name]


class TestCourseClassImport:
    async def test_import_course_classes_normal(self, db_session, course, class_pair):
        data = csv_text(LINKS, (course.name, "一班", 1), (course.name, "一班", 2))
        result = await import_course_classes_csv(db_session, data)
        assert result.success_count == 2
        rows = await db_session.execute(
            select(CourseClass.course_id, CourseClass.class_id, CourseClass.grade).order_by(
                CourseClass.grade
            )
        )
        assert rows.all() == [(course.id, group.id, group.grade) for group in class_pair]

    @pytest.mark.parametrize(
        ("row", "field"),
        [(("课程乙", "一班", 1), "课程乙"), (("数据结构", "三班", 1), "三班")],
    )
    async def test_missing_link_target(self, db_session, course, class_pair, row, field):
        result = await import_course_classes_csv(db_session, csv_text(LINKS, row))
        assert result.error_count == 1
        assert field in result.errors[0] and "不存在" in result.errors[0]
        assert await count_rows(db_session, CourseClass) == 0

    async def test_import_course_classes_duplicate(self, db_session, course, class_pair):
        row = (course.name, "一班", 1)
        result = await import_course_classes_csv(db_session, csv_text(LINKS, row, row))
        assert result.success_count == await count_rows(db_session, CourseClass) == 1
        assert result.error_count == 0
        assert result.warnings == ["第3行: 关联重复，已跳过"]


class TestImportReports:
    async def test_error_detail_and_counts(self, db_session):
        """错误计数表示校验错误条数。任一行不合法，单表不会写入有效行。"""
        data = csv_text(
            TEACHERS,
            ("教师A", "full_time", 5),
            ("", "full_time", -1),
            ("教师C", "part_time", 3),
        )
        result = await import_teachers_csv(db_session, data)
        assert isinstance(result, ImportErrorReport)
        assert result.error_count == len(result.errors) == 2
        assert all("第3行" in error for error in result.errors)
        assert result.to_dict()["success"] is False
        assert result.success_count == await count_rows(db_session, Teacher) == 0

    async def test_csv_report_structure(self, client, db_session):
        content = csv_text(TEACHERS, ("教师,甲", "full_time", 5)).encode("utf-8-sig")
        response = await client.post(
            f"{API}/import/teachers", files={"file": ("teachers.csv", content, "text/csv")}
        )
        assert response.status_code == 200
        assert response.json() == {
            "code": 0,
            "success": True,
            "success_count": 1,
            "error_count": 0,
            "errors": [],
            "warnings": [],
        }
        assert await db_session.scalar(select(Teacher.name)) == "教师,甲"

    async def test_validate_empty_data(self, db_session):
        result = await validate_all_data(db_session)
        assert result["valid"] is False
        assert any("教师表为空" in e for e in result["errors"])
        assert any("时段表为空" in w for w in result["warnings"])


class TestExcelImport:
    async def test_import_excel(self, client, db_session):
        workbook = Workbook()
        workbook.active.append(["*name", "*teacher_type", "*max_slots"])
        workbook.active.append(["教师甲", "full_time", 4])
        response = await client.post(
            f"{API}/import-excel/teachers",
            files={"file": ("teachers.xlsx", workbook_bytes(workbook))},
        )
        assert response.status_code == 200
        assert response.json()["success_count"] == 1
        assert await db_session.scalar(select(Teacher.max_slots)) == 4

    @pytest.mark.parametrize("mode", ["all-in-one", "separate"])
    async def test_template_roundtrip(self, client, db_session, sample_time_slots, mode):
        """按真实用户操作下载后原样回传示例，确认单表和全量模板的引用均有效。"""
        entities = [
            "majors",
            "teachers",
            "classrooms",
            "classes",
            "courses",
            "course-classes",
            "students",
        ]
        if mode == "all-in-one":
            template = await client.get(f"{API}/templates/all-in-one")
            assert template.status_code == 200
            response = await client.post(
                f"{API}/import-excel-all", files={"file": ("all.xlsx", template.content)}
            )
            assert response.status_code == 200
            report = response.json()["data"]
            assert report["success"] is True, report
            assert [s["entity"] for s in report["sheets"]] == entities
            assert all(s["success_count"] == 1 for s in report["sheets"])
        else:
            for entity in entities:
                template = await client.get(f"{API}/templates/{entity}")
                assert template.status_code == 200
                response = await client.post(
                    f"{API}/import-excel/{entity}",
                    files={"file": (f"{entity}.xlsx", template.content)},
                )
                assert response.status_code == 200
                report = response.json()
                assert report["success"] is True, report
                assert report["success_count"] == 1
        for model in (Major, Teacher, Classroom, Class, Course, CourseClass, Student):
            assert await count_rows(db_session, model) == 1
        assert await db_session.scalar(select(Class.major_id)) == await db_session.scalar(
            select(Major.id)
        )
        assert (
            await db_session.scalar(select(Course.dept_assigned_time_slot_id))
            == sample_time_slots[0].id
        )
        assert (
            await db_session.scalar(select(Course.dept_assigned_date))
            == sample_time_slots[0].day_of_week
        )
        group_id = await db_session.scalar(select(Class.id))
        assert group_id is not None
        assert await db_session.scalar(select(Student.class_id)) == group_id
        assert await db_session.scalar(select(CourseClass.class_id)) == group_id
        assert await db_session.scalar(select(CourseClass.course_id)) == await db_session.scalar(
            select(Course.id)
        )

    @pytest.mark.xfail(
        strict=True, raises=pytest.fail.Exception, reason="全量导入某表校验失败时仍会提交其他表"
    )
    async def test_cascade_import_rolls_back_on_error(self, client, db_session):
        workbook = Workbook()
        workbook.active.title = "专业"
        workbook.active.append(["name"])
        workbook.active.append(["不应写入的专业"])
        teachers = workbook.create_sheet("教师")
        teachers.append(["name"])  # 缺少类型和最大场次
        teachers.append(["教师甲"])
        response = await client.post(
            f"{API}/import-excel-all", files={"file": ("invalid.xlsx", workbook_bytes(workbook))}
        )
        assert response.status_code == 200
        report = response.json()["data"]
        assert report["success"] is False
        assert report["sheets"][1]["error_count"] == 1
        if await count_rows(db_session, Major):
            pytest.fail("后续工作表校验失败时必须回滚前面写入的专业")
