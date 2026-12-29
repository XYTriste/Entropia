"""导出服务与下载接口。重新读取工作簿，逐表核对考场、班级与监考。"""

import json
from datetime import date, datetime, timezone
from io import BytesIO

import pytest
from fastapi import HTTPException
from openpyxl import load_workbook

from app.models import (
    Class,
    Classroom,
    Course,
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    ExamTeacher,
    Major,
    PatrolTeacher,
    ScheduleVersion,
    Teacher,
    TimeSlot,
)
from app.models.exam import ExamLabel, ExamStatus
from app.models.exam_teacher import ExamTeacherRole
from app.models.schedule_version import ScheduleVersionStatus
from app.models.teacher import TeacherType
from app.services.export_service import (
    export_excel,
    export_json,
    export_sql,
    export_teacher_stats_excel,
)

API = "/api/import-export/export"
STATS = "教师监考场次统计表"
SHEETS = ["排考总览表", "教师监考表", "班级通知表", "考场签到表", "流动监考巡查表", STATS]
TIME_RANGE = "08:30-10:10"


def monday_morning(day):
    return TimeSlot(
        exam_date=date(2026, 6, day),
        day_of_week=1,
        slot_code="T1",
        start_time="08:30",
        end_time="10:10",
    )


@pytest.fixture
async def old_published_without_snapshot(db_session):
    """同一考场两个班，同一巡考教师在时段表与考试表均有记录。"""
    major = Major(name="数学")
    first = Class(id=21, name="一班", grade=1, student_count=12, major=major)
    second = Class(id=22, name="二班", grade=1, student_count=18, major=major)
    room = Classroom(id=31, name="A-101", capacity=30)
    fixed = Teacher(id=41, name="陈老师", teacher_type=TeacherType.FULL_TIME, max_slots=5)
    patrol = Teacher(id=42, name="丁老师", teacher_type=TeacherType.PART_TIME, max_slots=3)
    slot = monday_morning(1)
    slot.id = 51
    slot.patrol_teachers = [PatrolTeacher(teacher=patrol)]
    exam = Exam(
        id=61,
        course=Course(id=71, name="数据结构", needs_ab=True),
        time_slot=slot,
        status=ExamStatus.SCHEDULED,
        exam_label=ExamLabel.A,
        classroom_assignments=[
            ExamClassroom(
                classroom=room,
                total_students=30,
                class_assignments=[
                    ExamClassroomClass(class_=group, student_count=group.student_count)
                    for group in (first, second)
                ],
            )
        ],
        teacher_assignments=[
            ExamTeacher(teacher=fixed, role=ExamTeacherRole.FIXED, classroom=room),
            ExamTeacher(teacher=patrol, role=ExamTeacherRole.PATROL),
        ],
    )
    version = ScheduleVersion(
        version_no="published",
        status=ScheduleVersionStatus.PUBLISHED,
        created_at=datetime.now(timezone.utc),
    )
    db_session.add_all([exam, version])
    await db_session.flush()
    # 重新加载关联，避免 SQLAlchemy 的身份映射掩盖导出时漏查的字段。
    db_session.expunge_all()
    return version.id


def snapshot_for_test():
    snapshot = {
        "success": True,
        "exams": [
            {
                "exam_id": 1,
                "course_id": 71,
                "course_name": "数据结构",
                "course_type": "major",
                "exam_label": "B",
                "time_slot_id": 51,
                "day_of_week": 1,
                "slot_code": "T1",
                "exam_date": "2026-06-01",
                "start_time": "08:30",
                "end_time": "10:10",
                "classrooms": [
                    {
                        "classroom_id": 31,
                        "classroom_name": "A-101",
                        "capacity": 30,
                        "student_count": 12,
                        "class_ids": [21],
                        "class_assignments": [
                            {"class_id": 21, "class_name": "一班", "student_count": 12}
                        ],
                    }
                ],
                "teachers": [
                    {
                        "teacher_id": 41,
                        "teacher_name": "陈老师",
                        "role": "fixed",
                        "classroom_id": 31,
                    }
                ],
            }
        ],
        "patrol_teachers": [],
        "violations": [],
    }
    return snapshot


def frozen_inputs():
    return json.dumps(
        {
            "teachers": [
                {"id": 41, "name": "陈老师", "teacher_type": "full_time", "max_slots": 5},
                {"id": 42, "name": "丁老师", "teacher_type": "part_time", "max_slots": 3},
            ],
            "courses": [
                {
                    "id": 71,
                    "name": "数据结构",
                    "class_links": [
                        {"class_": {"id": 21, "name": "一班", "grade": 1}},
                        {"class_": {"id": 22, "name": "二班", "grade": 1}},
                    ],
                }
            ],
        },
        ensure_ascii=False,
    )


@pytest.fixture
async def published_schedule(db_session, old_published_without_snapshot):
    """显式版本必须有自己的快照。缺快照的旧发布标记由独立用例覆盖。"""
    version = await db_session.get(ScheduleVersion, old_published_without_snapshot)
    snapshot = snapshot_for_test()
    exam = snapshot["exams"][0]
    exam.update(exam_id=61, exam_label="A", is_locked=False)
    room = exam["classrooms"][0]
    room.update(student_count=30, class_ids=[21, 22])
    room["class_assignments"].append({"class_id": 22, "class_name": "二班", "student_count": 18})
    exam["teachers"].append(
        {"teacher_id": 42, "teacher_name": "丁老师", "role": "patrol", "classroom_id": None}
    )
    snapshot["patrol_teachers"] = [
        {"time_slot_id": 51, "teacher_ids": [42], "teacher_names": ["丁老师"]}
    ]
    version.data_snapshot = json.dumps(snapshot, ensure_ascii=False)
    version.inputs_snapshot = frozen_inputs()
    await db_session.flush()
    return version.id


@pytest.fixture
async def draft_id(db_session, published_schedule):
    """草稿卷别、班级和人数与现行表不同，教师名册按该版本冻结。"""
    snapshot = snapshot_for_test()
    draft = ScheduleVersion(
        inputs_snapshot=frozen_inputs(),
        version_no="draft",
        status=ScheduleVersionStatus.DRAFT,
        data_snapshot=json.dumps(snapshot, ensure_ascii=False),
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(draft)
    await db_session.flush()
    return draft.id


class TestExcelExport:
    async def test_export_all_sheets(self, db_session, published_schedule):
        payload = await export_excel(db_session, version_id=published_schedule)
        assert payload[:2] == b"PK"
        workbook = load_workbook(BytesIO(payload))
        assert workbook.sheetnames == SHEETS
        assert [ws.max_row for ws in workbook] == [3, 3, 3, 2, 2, 4]

    async def test_overview(self, db_session, published_schedule):
        workbook = load_workbook(BytesIO(await export_excel(db_session)))
        header, *rows = workbook["排考总览表"].values
        assert header == (
            "序号",
            "课程名称",
            "AB卷",
            "星期",
            "时段",
            "时间",
            "教室",
            "监考教师",
            "班级",
            "人数",
        )
        assert sorted(rows) == [
            (
                1,
                "数据结构",
                "A",
                "2026-06-01 周一",
                "T1",
                TIME_RANGE,
                "A-101",
                "陈老师",
                "一班",
                12,
            ),
            (
                1,
                "数据结构",
                "A",
                "2026-06-01 周一",
                "T1",
                TIME_RANGE,
                "A-101",
                "陈老师",
                "二班",
                18,
            ),
        ]

    async def test_teacher_schedule(self, db_session, published_schedule):
        workbook = load_workbook(BytesIO(await export_excel(db_session)))
        header, *rows = workbook["教师监考表"].values
        assert header == (
            "教师姓名",
            "教师类型",
            "星期",
            "时段",
            "时间",
            "课程",
            "AB卷",
            "监考角色",
            "教室",
        )
        assert rows == [
            (
                "丁老师",
                "兼职",
                "2026-06-01 周一",
                "T1",
                TIME_RANGE,
                "数据结构",
                "A",
                "流动监考",
                None,
            ),
            (
                "陈老师",
                "专任",
                "2026-06-01 周一",
                "T1",
                TIME_RANGE,
                "数据结构",
                "A",
                "固定监考",
                "A-101",
            ),
        ]

    async def test_class_notices(self, db_session, published_schedule):
        workbook = load_workbook(BytesIO(await export_excel(db_session)))
        header, *rows = workbook["班级通知表"].values
        assert header == (
            "班级名称",
            "年级",
            "星期",
            "时段",
            "时间",
            "课程",
            "AB卷",
            "考场",
            "考生数",
        )
        assert sorted(rows) == [
            ("一班", 1, "2026-06-01 周一", "T1", TIME_RANGE, "数据结构", "A", "A-101", 12),
            ("二班", 1, "2026-06-01 周一", "T1", TIME_RANGE, "数据结构", "A", "A-101", 18),
        ]

    async def test_classroom_sign_in(self, db_session, published_schedule):
        workbook = load_workbook(BytesIO(await export_excel(db_session)))
        header, row = workbook["考场签到表"].values
        assert header == (
            "教室名称",
            "星期",
            "时段",
            "时间",
            "课程",
            "AB卷",
            "应到人数",
            "监考教师",
        )
        assert row == ("A-101", "2026-06-01 周一", "T1", TIME_RANGE, "数据结构", "A", 30, "陈老师")

    async def test_patrol(self, db_session, published_schedule):
        workbook = load_workbook(BytesIO(await export_excel(db_session)))
        header, row = workbook["流动监考巡查表"].values
        assert header == ("星期", "时段", "时间", "流动监考1", "流动监考2", "流动监考3")
        assert row == ("2026-06-01 周一", "T1", TIME_RANGE, "丁老师", None, None)

    async def test_stats_match_standalone_download(self, db_session, published_schedule):
        """统计按工号顺序排列，同一教师的同一场巡考只统计一次。"""
        complete = load_workbook(BytesIO(await export_excel(db_session)))
        stats = load_workbook(BytesIO(await export_teacher_stats_excel(db_session)))
        assert stats.sheetnames == [STATS]
        sheet = stats.active
        assert list(complete[STATS].values) == list(sheet.values)
        assert sheet.freeze_panes == "I3"
        assert sheet["H1"].value == "承担监考场次"
        assert sheet["I1"].value == "2026-06-01"
        assert sheet["I2"].value == "1"
        assert [sheet["D3"].value, sheet["D4"].value] == ["陈老师", "丁老师"]
        for row in sheet.iter_rows(min_row=3, values_only=True):
            assert row[7] == row[8] == 1
            assert row[8:].count(1) == 1

    async def test_same_weekday_in_two_weeks(self, db_session, published_schedule):
        exam = Exam(
            course=Course(name="操作系统"),
            status=ExamStatus.SCHEDULED,
            time_slot=monday_morning(8),
            classroom_assignments=[ExamClassroom(classroom_id=31, total_students=12)],
            teacher_assignments=[
                ExamTeacher(teacher_id=41, role=ExamTeacherRole.FIXED, classroom_id=31)
            ],
        )
        db_session.add(exam)
        await db_session.flush()
        db_session.expunge_all()
        sheet = load_workbook(BytesIO(await export_teacher_stats_excel(db_session))).active
        dates, _, first_teacher, _ = sheet.values
        assert first_teacher[3] == "陈老师"
        assert first_teacher[7] == 2
        assert "2026-06-08" in dates
        for day in ("2026-06-01", "2026-06-08"):
            assert first_teacher[dates.index(day)] == 1
        assert first_teacher[8:].count(1) == 2


class TestJsonExport:
    async def test_export_json_structure(self, db_session, published_schedule):
        data = await export_json(db_session, version_id=published_schedule)
        assert json.loads(json.dumps(data)) == data
        assert datetime.fromisoformat(data["export_time"]).utcoffset().total_seconds() == 8 * 3600
        assert data["total_exams"] == len(data["exams"]) == 1
        exam = data["exams"][0]
        assert exam["id"] == 61
        assert exam["course_id"] == 71
        assert exam["course_name"] == "数据结构"
        assert exam["course_type"] == "major"
        assert exam["exam_label"] == "A"
        assert exam["status"] == "scheduled"
        assert exam["is_locked"] is False
        assert exam["time_slot"] == {
            "id": 51,
            "period_id": None,
            "exam_date": "2026-06-01",
            "day_of_week": 1,
            "slot_code": "T1",
            "start_time": "08:30",
            "end_time": "10:10",
        }

    async def test_export_json_room_and_teacher_details(self, db_session, published_schedule):
        exam = (await export_json(db_session))["exams"][0]
        (room,) = exam["classrooms"]
        assert (room["classroom_id"], room["classroom_name"], room["total_students"]) == (
            31,
            "A-101",
            30,
        )
        assert sorted(room["classes"], key=lambda item: item["class_id"]) == [
            {"class_id": 21, "class_name": "一班", "student_count": 12},
            {"class_id": 22, "class_name": "二班", "student_count": 18},
        ]
        assert sorted(exam["teachers"], key=lambda item: item["teacher_id"]) == [
            {
                "teacher_id": 41,
                "teacher_name": "陈老师",
                "role": "fixed",
                "classroom_id": 31,
                "patrol_group_name": None,
            },
            {
                "teacher_id": 42,
                "teacher_name": "丁老师",
                "role": "patrol",
                "classroom_id": None,
                "patrol_group_name": None,
            },
        ]

    async def test_export_json_api(self, client, published_schedule):
        response = await client.get(f"{API}/json", params={"version_id": published_schedule})
        assert response.status_code == 200
        payload = response.json()
        assert payload["code"] == 0
        assert payload["data"]["total_exams"] == 1
        assert payload["data"]["exams"][0]["course_name"] == "数据结构"


class TestSqlExport:
    async def test_export_sql_contains_insert(self, db_session, published_schedule):
        sql = await export_sql(db_session, version_id=published_schedule)
        assert sql.count("INSERT INTO exams ") == 1
        assert sql.count("INSERT INTO exam_classrooms ") == 1
        assert sql.count("INSERT INTO exam_teachers ") == 2
        assert "VALUES (61, 71, 51, 'A'" in sql
        assert "VALUES (61, 31, 30, CURRENT_TIMESTAMP" in sql
        assert "VALUES (61, 41, 'FIXED', 31, NULL," in sql
        assert "VALUES (61, 42, 'PATROL', NULL, NULL," in sql

    async def test_export_sql_api(self, client, published_schedule):
        response = await client.get(f"{API}/sql", params={"version_id": published_schedule})
        assert response.status_code == 200
        assert ".sql" in response.headers["content-disposition"]
        assert "INSERT INTO exams " in response.text


class TestEmptyDataExport:
    async def test_empty_excel_export(self, db_session):
        workbook = load_workbook(BytesIO(await export_excel(db_session)))
        assert workbook.sheetnames == SHEETS
        assert [sheet.max_row for sheet in workbook] == [1, 1, 1, 1, 1, 2]

    async def test_empty_json_export(self, db_session):
        data = await export_json(db_session)
        assert data["total_exams"] == 0
        assert data["exams"] == []

    async def test_empty_sql_export(self, db_session):
        sql = await export_sql(db_session)
        assert "INSERT INTO" not in sql
        assert "BEGIN;" in sql and sql.endswith("COMMIT;")


class TestExportRoutes:
    @pytest.mark.parametrize(
        ("endpoint", "sheets"), [("excel", SHEETS), ("teacher-stats", [STATS])]
    )
    async def test_download_excel(self, client, published_schedule, endpoint, sheets):
        response = await client.get(f"{API}/{endpoint}", params={"version_id": published_schedule})
        assert response.status_code == 200
        assert response.headers["content-type"] == (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        filename = response.headers["content-disposition"]
        assert f"_v{published_schedule}" in filename and ".xlsx" in filename
        workbook = load_workbook(BytesIO(response.content))
        assert workbook.sheetnames == sheets
        assert workbook[STATS]["H3"].value == 1

    async def test_invalid_format(self, client):
        response = await client.get(f"{API}/invalid")
        assert response.status_code == 404

    @pytest.mark.parametrize("exporter", [export_sql, export_json])
    async def test_missing_session(self, exporter):
        with pytest.raises((AttributeError, TypeError)):
            await exporter(None)


class TestDraftExport:
    @pytest.mark.parametrize("exporter", [export_json, export_excel, export_teacher_stats_excel])
    async def test_export_from_snapshot(self, db_session, draft_id, exporter):
        payload = await exporter(db_session, version_id=draft_id)
        if exporter is export_json:
            (exam,) = payload["exams"]
            assert exam["exam_label"] == "B"
            assert exam["classrooms"][0]["total_students"] == 12
        elif exporter is export_excel:
            sheet = load_workbook(BytesIO(payload))["排考总览表"]
            assert sheet["C2"].value == "B" and sheet["J2"].value == 12
        else:
            sheet = load_workbook(BytesIO(payload))[STATS]
            assert sheet["H3"].value == 1 and sheet["H4"].value == 0

    async def test_export_sql_from_snapshot(self, db_session, draft_id):
        sql = await export_sql(db_session, version_id=draft_id)
        assert "INSERT INTO exam_classroom_classes " in sql
        assert "VALUES (1, 31, 12," in sql
        assert "VALUES (61, " not in sql
        assert "INSERT INTO exams " in sql
        assert "'B'" in sql


@pytest.mark.parametrize(
    "exporter", [export_excel, export_teacher_stats_excel, export_json, export_sql]
)
async def test_old_published_without_snapshot_never_uses_current_projection(
    db_session, old_published_without_snapshot, exporter
):
    with pytest.raises(HTTPException) as exc:
        await exporter(db_session, version_id=old_published_without_snapshot)
    assert exc.value.status_code == 409
    assert "快照" in exc.value.detail
    assert (await export_json(db_session))["exams"][0]["id"] == 61
