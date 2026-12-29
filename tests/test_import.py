"""CSV 与 Excel 导入。通过数据库查询核对计数、关联和错误时的写入范围。"""

import csv
from io import BytesIO, StringIO

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError

from app.models import (
    AuditLog,
    Class,
    Classroom,
    Course,
    CourseClass,
    Major,
    Student,
    Teacher,
    TimeSlot,
)
from app.services.import_service import (
    ImportErrorReport,
    import_classrooms_csv,
    import_course_classes_csv,
    import_courses_csv,
    import_students_csv,
    import_teachers_csv,
    validate_all_data,
)
from app.services.import_templates import generate_all_in_one_template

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

    async def test_import_classrooms_duplicate_name(self, db_session):
        data = csv_text(
            CLASSROOMS,
            ("A-101", 80, "regular", "A楼", 1),
            ("A-101", 100, "regular", "A楼", 2),
        )
        result = await import_classrooms_csv(db_session, data)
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
        payload = response.json()
        legacy = {
            "code": 0,
            "success": True,
            "success_count": 1,
            "error_count": 0,
            "errors": [],
            "warnings": [],
        }
        assert {key: payload[key] for key in legacy} == legacy
        assert payload["data"]["committed"] is True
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
        assert report["committed"] is False
        assert await count_rows(db_session, Major) == 0


IMPORT_TABLES = (Major, Teacher, Classroom, Class, Course, CourseClass, Student)


async def assert_counts(db, expected=0, *, audits=0):
    for model in IMPORT_TABLES:
        assert await count_rows(db, model) == expected, model.__name__
    assert await count_rows(db, AuditLog) == audits


async def post_workbook(client, workbook, *, entity=None, dry_run=False):
    url = f"{API}/import-excel/{entity}" if entity else f"{API}/import-excel-all"
    content = workbook if isinstance(workbook, bytes) else workbook_bytes(workbook)
    result = await client.post(
        url, params={"dry_run": dry_run}, files={"file": ("导入.xlsx", content)}
    )
    assert result.status_code == 200, result.text
    return result.json()["data"]


def full_template():
    return load_workbook(BytesIO(generate_all_in_one_template()))


def single_sheet(headers, *rows):
    book = Workbook()
    book.active.append(headers)
    for row in rows:
        book.active.append(row)
    return book


class TestWorkbookPreflight:
    async def test_whole_workbook_dry_run_performs_no_writes(
        self, client, engine, db_session, sample_time_slots
    ):
        """即使后续回滚也不能先插入试运行数据。反向表顺序仍能解析新外键。"""
        await db_session.commit()
        workbook = full_template()
        workbook.move_sheet("学生", offset=-6)
        workbook["课程班级关联"].title = "course-classes"
        workbook["学生"]["A2"] = 347
        workbook["学生"]["A2"].number_format = "000000"
        data = workbook_bytes(workbook)
        writes = []

        def observe(conn, cursor, statement, params, ctx, many):
            if statement.upper().lstrip().startswith(("INSERT ", "UPDATE ", "DELETE ")):
                writes.append(statement)

        event.listen(engine.sync_engine, "before_cursor_execute", observe)
        try:
            preview = await post_workbook(client, data, dry_run=True)
            assert preview["success"] is preview["dry_run"] is True
            assert preview["committed"] is False and preview["success_count"] == 0
            assert preview["valid_count"] == preview["total_count"] == 7
            assert all(s["success_count"] == 0 and s["valid_count"] == 1 for s in preview["sheets"])
            assert writes == []
            await assert_counts(db_session)
        finally:
            event.remove(engine.sync_engine, "before_cursor_execute", observe)

        result = await post_workbook(client, data)
        assert result["success"] is result["committed"] is True
        assert result["dry_run"] is False
        assert result["success_count"] == 7
        await assert_counts(db_session, 1, audits=1)
        assert await db_session.scalar(select(Student.student_no)) == "000347"
        assert await db_session.scalar(select(AuditLog.action)) == "api_write"

    @pytest.mark.parametrize("dry_run", [True, False])
    async def test_last_sheet_errors_report_physical_cells(
        self, client, db_session, sample_time_slots, dry_run
    ):
        book = full_template()
        book["学生"].append([])
        book["学生"].append(["STU000002", "李四", "不存在的班级", 1])
        book["学生"].append(["STU000001", "重号", "计算机科学与技术大一1班", 1])
        result = await post_workbook(client, book, dry_run=dry_run)
        assert result["success"] is result["committed"] is False
        assert result["total_count"] == 9 and result["valid_count"] == 7
        assert result["error_count"] == 2 and result["success_count"] == 0
        assert all(s["success_count"] == 0 for s in result["sheets"])
        assert [(i["sheet_name"], i["row"], i["column"], i["cell"]) for i in result["issues"]] == [
            ("学生", 4, "class_name", "C4"),
            ("学生", 5, "student_no", "A5"),
        ]
        await assert_counts(db_session)

    async def test_recheck_database_on_submit(self, client, db_session, sample_time_slots):
        book = full_template()
        assert (await post_workbook(client, book, dry_run=True))["success"]
        db_session.add(Classroom(name=" A101 ", capacity=7))
        await db_session.commit()
        result = await post_workbook(client, book)
        assert result["committed"] is False
        assert result["issues"][0]["entity"] == "classrooms"
        assert result["issues"][0]["cell"] == "A2"
        assert (await db_session.scalars(select(Classroom.capacity))).all() == [7]
        assert await count_rows(db_session, Major) == await count_rows(db_session, AuditLog) == 0

    @pytest.mark.parametrize(
        ("kind", "message"),
        [
            ("missing", "缺少工作表"),
            ("extra", "未知工作表"),
            ("duplicate", "工作表重复"),
            ("empty", "没有数据行"),
            ("empty-header", "缺少表头"),
            ("duplicate-column", "列名重复"),
            ("unknown-column", "无法识别的列名"),
            ("no-header", "没有表头的数据列"),
        ],
    )
    async def test_invalid_structure_blocks_every_sheet(
        self, client, db_session, sample_time_slots, kind, message
    ):
        book = full_template()
        sheet = book["专业"]
        if kind == "missing":
            book.remove(sheet)
        elif kind == "extra":
            book.create_sheet("多余工作表")
        elif kind == "duplicate":
            book.create_sheet("majors")
        elif kind == "empty":
            sheet.delete_rows(2)
        elif kind == "empty-header":
            sheet["A1"] = None
        elif kind == "duplicate-column":
            sheet["B1"] = " Name "
        elif kind == "unknown-column":
            sheet["B1"] = "nmae"
        elif kind == "no-header":
            sheet["C2"] = "未知字段"
        report = await post_workbook(client, book)
        assert report["committed"] is report["success"] is False
        assert any(message in issue["message"] for issue in report["issues"]), report
        await assert_counts(db_session)

    async def test_cross_sheet_failures_are_reported_together(
        self, client, db_session, sample_time_slots
    ):
        book = full_template()
        book["班级"]["B2"] = "未知专业"
        book["课程班级关联"]["A2"] = "未知课程"
        book["教室"]["E2"] = "3.5"
        book["教师"]["C2"] = "=2+3"
        result = await post_workbook(client, book)
        errors = {(i["entity"], i["cell"]) for i in result["issues"]}
        assert errors == {
            ("classes", "B2"),
            ("classrooms", "E2"),
            ("teachers", "C2"),
            ("course-classes", "A2"),
            ("course-classes", "B2"),
            ("students", "C2"),
        }
        await assert_counts(db_session)

    async def test_database_failure_in_last_table_rolls_back_all(
        self, client, engine, db_session, sample_time_slots
    ):
        db_session.add(Major(name="保留已有记录"))
        await db_session.commit()
        executed = []

        def reject_students(conn, cursor, statement, params, ctx, many):
            if statement.startswith("INSERT INTO "):
                table = statement.split()[2]
                executed.append(table)
                if table == "students":
                    raise IntegrityError(statement, params, ValueError("不应回显数据库原始错误"))

        event.listen(engine.sync_engine, "before_cursor_execute", reject_students)
        try:
            result = await post_workbook(client, full_template())
        finally:
            event.remove(engine.sync_engine, "before_cursor_execute", reject_students)
        assert executed == [model.__tablename__ for model in IMPORT_TABLES]
        assert result["success"] is result["committed"] is False
        assert result["issues"][0]["entity"] == "students"
        assert result["issues"][0]["row"] == 2
        assert "回滚" in result["errors"][0] and "不应回显" not in str(result)
        assert result["success_count"] == 0 and all(
            s["success_count"] == 0 for s in result["sheets"]
        )
        assert (await db_session.scalars(select(Major.name))).all() == ["保留已有记录"]
        for model in IMPORT_TABLES[1:] + (AuditLog,):
            assert await count_rows(db_session, model) == 0


class TestSingleSheetPreflight:
    async def test_corrupt_file_and_wrong_sheet(self, client, db_session):
        book = single_sheet(TEACHERS, ("教师甲", "full_time", 4))
        book.active.title = "课程"
        extra = single_sheet(TEACHERS, ("教师甲", "full_time", 4))
        extra.create_sheet("第二张")
        for payload in (b"broken", book, extra):
            result = await post_workbook(client, payload, entity="teachers")
            assert result["success"] is result["committed"] is False
            assert result["error_count"] == 1
        await assert_counts(db_session)

    async def test_csv_preview_reports_true_lines_and_no_writes(self, client, db_session):
        content = csv_text(
            TEACHERS, ("教师\n甲", "full_time", 3), (), ("教师乙", "full_time", "-1")
        )
        result = await client.post(
            f"{API}/import/teachers?dry_run=true",
            files={"file": ("test.csv", content.encode("utf-8"))},
        )
        assert result.status_code == 200
        payload = result.json()
        assert payload["success"] is payload["data"]["committed"] is False
        assert payload["data"]["valid_count"] == 1
        assert payload["data"]["issues"][0]["cell"] == "C5"
        assert payload["errors"] == payload["data"]["errors"]
        await assert_counts(db_session)

    async def test_preview_single_sheet_and_repeated_teacher_warning(self, client, db_session):
        book = single_sheet(TEACHERS, ("教师甲", "full_time", 4))
        pre = await post_workbook(client, book, entity="teachers", dry_run=True)
        assert pre["valid_count"] == 1 and pre["success_count"] == 0
        assert pre["success"] and not pre["committed"]
        await assert_counts(db_session)
        assert (await post_workbook(client, book, entity="teachers"))["success"]
        repeat = await post_workbook(client, book, entity="teachers", dry_run=True)
        assert repeat["success"] and "重名" in repeat["warnings"][0]
        assert await count_rows(db_session, Teacher) == await count_rows(db_session, AuditLog) == 1

    @pytest.mark.parametrize(
        ("column", "invalid"),
        [
            ("student_count", "-1"),
            ("student_count", "人数"),
            ("student_count", 2147483648),
            ("name", " " * 8),
            ("grade", 0),
            ("grade", 5),
            ("major_id", 9999),
            ("major_name", "未知专业"),
        ],
    )
    async def test_class_values_not_coerced_to_defaults(self, client, db_session, column, invalid):
        major = Major(name="数学")
        db_session.add(major)
        await db_session.flush()
        fields = {
            "name": "一班",
            "major_name": "数学",
            "major_id": major.id,
            "grade": 1,
            "student_count": 30,
        }
        fields[column] = invalid
        book = single_sheet(list(fields), list(fields.values()))
        result = await post_workbook(client, book, entity="classes")
        assert result["success"] is False and result["issues"][0]["column"] == column
        assert await count_rows(db_session, Class) == 0

    async def test_major_id_and_name_must_match(self, client, db_session):
        a, b = Major(name="数学"), Major(name="计算机")
        db_session.add_all([a, b])
        await db_session.flush()
        book = single_sheet(
            ["name", "grade", "major_name", "major_id"], ["一班", 1, "计算机", a.id]
        )
        result = await post_workbook(client, book, entity="classes")
        assert result["issues"][0]["cell"] == "D2"
        assert await count_rows(db_session, Class) == 0
        valid = single_sheet(["name", "grade", "major_id"], ["一班", 1, b.id])
        assert (await post_workbook(client, valid, entity="classes"))["committed"]
        assert await db_session.scalar(select(Class.major_id)) == b.id

    async def test_ambiguous_course_is_never_chosen(self, db_session, class_pair):
        db_session.add_all([Course(name="算法"), Course(name="算法")])
        await db_session.flush()
        report = await import_course_classes_csv(db_session, csv_text(LINKS, ("算法", "一班", 1)))
        assert not report.success and report.issues[0].column == "course_name"
        assert "重名" in report.issues[0].message
        assert await count_rows(db_session, CourseClass) == 0

    async def test_public_slot_references(self, db_session, sample_time_slots):
        t1, t2 = sample_time_slots[:2]
        rows = [
            ("不存在", "public", False, 1, 123456),
            ("星期不一致", "public", False, 2, t1.id),
            ("AB卷无后续", "public", True, 1, t2.id),
            ("专业课误填", "major", False, "", t1.id),
        ]
        report = await import_courses_csv(db_session, csv_text(COURSES, *rows))
        assert [e.cell for e in report.issues] == ["E2", "E3", "E4", "E5"]
        assert await count_rows(db_session, Course) == 0

    async def test_time_slot_invalid_clock_order_and_boolean(self, client, db_session):
        rows = [
            (1, "T1", "08:30", "10:00", True),
            (1, "T2", "09:30", "11:00", False),
            (2, "T1", "09:30", "08:00", True),
            (3, "T3", "25:00", "15:30", True),
            (4, "T4", "15:30", "17:00", "不清楚"),
            (1, "T1", "08:30", "10:00", True),
        ]
        book = single_sheet(
            ["day_of_week", "slot_code", "start_time", "end_time", "is_continuous"], *rows
        )
        result = await post_workbook(client, book, entity="time-slots")
        assert [i["cell"] for i in result["issues"]] == ["C3", "D4", "C5", "E6", "B7"]
        assert await count_rows(db_session, TimeSlot) == await count_rows(db_session, AuditLog) == 0


@pytest.mark.parametrize(
    ("case", "cell", "message"),
    [
        ("no_header", "A1", "缺少表头"),
        ("no_rows", "A2", "没有数据行"),
        ("empty_row", "A2", "没有数据行"),
        ("spaces_only", "A2", "空白字符"),
        ("spaces_after_valid", "B3", "空白字符"),
        ("missing_name", "A2", "教师姓名为空"),
    ],
)
async def test_blank_excel_input_locations(client, db_session, case, cell, message):
    book = Workbook()
    ws = book.active
    if case != "no_header":
        ws.append(TEACHERS)
    if case == "empty_row":
        ws.append([None, None, None])
    elif case == "spaces_only":
        ws.append(["　  ", " ", " "])
    elif case == "spaces_after_valid":
        ws.append(["张三", "full_time", 4])
        ws.append([None, " ", None])
    elif case == "missing_name":
        ws.append([" ", "full_time", 3])
    result = await post_workbook(client, book, entity="teachers")
    assert result["error_count"] == 1 and result["committed"] is False
    assert result["issues"][0]["cell"] == cell
    assert message in result["issues"][0]["message"]
    await assert_counts(db_session)


async def test_validate_api_after_template_and_unlinked_course(
    client, db_session, sample_time_slots
):
    empty = await client.get(f"{API}/import/validate")
    assert empty.status_code == 200
    assert empty.json()["data"]["valid"] is False
    template = await client.get(f"{API}/templates/all-in-one")
    assert (await post_workbook(client, template.content))["committed"]
    db_session.add(Course(name="未关联"))
    await db_session.flush()
    check = await client.get(f"{API}/import/validate")
    assert check.status_code == 200
    report = check.json()["data"]
    assert report["valid"] is True and report["errors"] == []
    assert [w for w in report["warnings"] if "关联" in w] == ["课程 '未关联' 没有关联任何班级"]


async def test_time_template_download_roundtrip(client, db_session):
    template = await client.get(f"{API}/templates/time-slots")
    assert template.status_code == 200
    preview = await post_workbook(client, template.content, entity="time-slots", dry_run=True)
    assert preview["success"] is True and preview["valid_count"] == 1
    assert await count_rows(db_session, TimeSlot) == 0
    submit = await post_workbook(client, template.content, entity="time-slots")
    assert submit["committed"] is True and submit["success_count"] == 1
    assert (await db_session.execute(select(TimeSlot.day_of_week, TimeSlot.slot_code))).all() == [
        (1, "T1")
    ]


async def test_existing_course_class_replay_makes_no_change(client, db_session, class_pair, course):
    book = single_sheet(LINKS, (course.name, "一班", 1))
    first = await post_workbook(client, book, entity="course-classes")
    assert first["success"] and first["committed"]
    replay = await post_workbook(client, book, entity="course-classes")
    assert replay["success"] and not replay["committed"]
    assert replay["success_count"] == 0 and replay["warnings"] == ["第2行: 关联重复，已跳过"]
    assert await count_rows(db_session, CourseClass) == await count_rows(db_session, AuditLog) == 1


async def test_csv_batch_database_failure_rolls_back_previous_rows(client, engine, db_session):
    data = csv_text(TEACHERS, ("张三", "full_time", 3), ("李四", "full_time", 4))
    attempts = []

    def reject_second_insert(conn, cursor, statement, params, ctx, many):
        if statement.startswith("INSERT INTO teachers "):
            attempts.append(statement)
            if len(attempts) == 2:
                raise IntegrityError(statement, params, ValueError("模拟第二行写入异常"))

    event.listen(engine.sync_engine, "before_cursor_execute", reject_second_insert)
    try:
        res = await client.post(
            f"{API}/import/teachers", files={"file": ("导入.csv", data.encode("utf-8"))}
        )
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", reject_second_insert)
    assert res.status_code == 200 and len(attempts) == 2
    assert res.json()["success_count"] == 0
    report = res.json()["data"]
    assert not report["committed"] and "回滚" in report["errors"][0]
    await assert_counts(db_session)
