"""核对跨周、并行考场、旧快照、版本隔离和报表文本编码。"""

import json
from copy import deepcopy
from io import BytesIO

import pytest
from fastapi import HTTPException
from openpyxl import load_workbook
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError

from app.models import (
    AuditLog,
    Course,
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    ExamTeacher,
    PatrolTeacher,
    ScheduleVersion,
    Teacher,
    TimeSlot,
)
from app.models.exam import ExamStatus
from app.models.exam_teacher import ExamTeacherRole
from app.services.export_service import (
    export_excel,
    export_json,
    export_sql,
    export_teacher_stats_excel,
)
from tests import test_export, test_period_results, test_versioning
from tests.test_export import API, STATS, monday_morning, snapshot_for_test
from tests.test_versioning import calendar, generate, switch

# 与单表、现行版本和历史查询测试共用相同的输入样例。
draft_id = test_export.draft_id
published_schedule = test_export.published_schedule
old_published_without_snapshot = test_export.old_published_without_snapshot
history = test_period_results.history
period = test_versioning.period


async def test_archived_weeks_patrol_and_parallel_courses(db_session, history):
    """同节两场只登记一份巡考。次周周一与首周周一各占四列。"""
    version = await db_session.get(ScheduleVersion, history["version_id"])
    snapshot = json.loads(version.data_snapshot)
    parallel = deepcopy(snapshot["exams"][0])
    parallel.update(exam_id=5, course_id=5, course_name="并行课程")
    room = parallel["classrooms"][0]
    room.update(classroom_id=71, classroom_name="另一考场")
    room["class_assignments"][0].update(class_id=92, class_name="另一班级")
    parallel["teachers"][0].update(teacher_id=23, teacher_name="另一监考", classroom_id=71)
    snapshot["exams"].append(parallel)
    version.data_snapshot = json.dumps(snapshot)
    await db_session.flush()

    report = await export_json(db_session, **history)
    assert report["version_status"] == "archived" and report["total_exams"] == 5
    assert [
        (t["teacher_id"], t["fixed_count"], t["patrol_count"], t["total_slots"])
        for t in report["teacher_workload"]
    ] == [(21, 4, 0, 4), (22, 0, 3, 3), (23, 1, 0, 1)]
    assert [p["time_slot_id"] for p in report["patrol_teachers"]] == [1, 2, 3, 4]
    for e in report["exams"]:
        assert [t["teacher_id"] for t in e["teachers"] if t["role"] == "patrol"] == [22]
        assert e["is_locked"]
    assert report["exams"][-1]["time_slot"]["exam_date"] == "2026-06-08"

    wb = load_workbook(BytesIO(await export_excel(db_session, **history)))
    stats = wb[STATS]
    assert stats["I1"].value == "2026-06-01" and stats["M1"].value == "2026-06-08"
    first, second, extra = list(stats.values)[2:]
    assert first[7] == 4 and second[7] == 3 and extra[7] == 1
    assert first[8:] == second[8:] == (1, 1, 1, None, 1, None, None, None)
    assert wb["流动监考巡查表"]["D2"].value == "旧巡考（东楼）"
    assert wb["流动监考巡查表"]["D5"].value == "旧巡考"
    duties = [r for r in wb["教师监考表"].values if r[0] == "旧巡考"]
    assert len(duties) == 4 and duties[0][5] == "旧课程1、并行课程"
    assert list(stats.values) == list(
        load_workbook(
            BytesIO(await export_teacher_stats_excel(db_session, **history))
        ).active.values
    )
    sql = await export_sql(db_session, **history)
    assert sql.count("INSERT INTO patrol_teachers ") == 4
    assert sql.count("INSERT INTO exam_classroom_classes ") == 5
    assert sql.count("INSERT INTO exam_teachers ") == 10
    assert "SET current_slots = 3, updated_at = CURRENT_TIMESTAMP WHERE id = 22;" in sql
    assert "'2026-06-08'" in sql


async def test_only_current_slot_patrol_is_also_counted(db_session, published_schedule):
    await db_session.execute(delete(ExamTeacher).where(ExamTeacher.role == ExamTeacherRole.PATROL))
    report = await export_json(db_session)
    assert [t["role"] for t in report["exams"][0]["teachers"]] == ["fixed", "patrol"]
    assert report["patrol_teachers"] == [
        {"time_slot_id": 51, "teacher_ids": [42], "teacher_names": ["丁老师"]}
    ]
    assert report["teacher_workload"][1]["patrol_count"] == 1


async def test_live_teacher_details_match_weekly_report(client, db_session, published_schedule):
    # 先录入次周，确保详情按日期、节次排序，不能简单按主键排序。
    for day, code in [(8, "T1"), (1, "T2")]:
        slot = monday_morning(day)
        if code == "T2":
            slot.slot_code, slot.start_time, slot.end_time = "T2", "10:30", "12:10"
        slot.patrol_teachers = [PatrolTeacher(teacher_id=42)]
        db_session.add(
            Exam(
                course=Course(name=f"课程{day}"),
                time_slot=slot,
                status=ExamStatus.SCHEDULED,
                classroom_assignments=[
                    ExamClassroom(
                        classroom_id=31,
                        total_students=12,
                        class_assignments=[ExamClassroomClass(class_id=21, student_count=12)],
                    )
                ],
                teacher_assignments=[
                    ExamTeacher(teacher_id=41, role=ExamTeacherRole.FIXED, classroom_id=31),
                    ExamTeacher(teacher_id=42, role=ExamTeacherRole.PATROL),
                ],
            )
        )
    for tid, total in ((41, 3), (42, 2)):
        teacher = await db_session.get(Teacher, tid)
        teacher.current_slots = total
    await db_session.commit()
    report = await export_json(db_session)
    sheet = load_workbook(BytesIO(await export_teacher_stats_excel(db_session))).active
    for index, (tid, role, total) in enumerate(((41, "fixed", 3), (42, "patrol", 2))):
        response = await client.get(f"/api/teachers/{tid}/exams")
        assert response.status_code == 200
        detail = response.json()["data"]
        assert detail["current_slots"] == detail[f"{role}_count"] == total
        assert report["teacher_workload"][index]["total_slots"] == total
        assert sheet.cell(3 + index, 8).value == total
        assert [(r["exam_date"], r["slot_code"]) for r in detail[f"{role}_exams"]] == [
            ("2026-06-01", "T1"),
            ("2026-06-01", "T2"),
            ("2026-06-08", "T1"),
        ]


async def test_old_draft_without_roster_never_uses_current_staff(db_session, draft_id):
    draft = await db_session.get(ScheduleVersion, draft_id)
    draft.inputs_snapshot = None
    await db_session.flush()
    report = await export_json(db_session, draft_id)
    assert [t["teacher_id"] for t in report["teacher_workload"]] == [41]
    assert report["exams"][0]["exam_label"] == "B"
    sheet = load_workbook(BytesIO(await export_teacher_stats_excel(db_session, draft_id))).active
    assert sheet.max_row == 3 and sheet["D3"].value == "陈老师" and sheet["H3"].value == 1


async def test_legacy_labels_and_grades_only_from_frozen_inputs(db_session, draft_id):
    version = await db_session.get(ScheduleVersion, draft_id)
    snapshot = json.loads(version.data_snapshot)
    inputs = json.loads(version.inputs_snapshot)
    course = inputs["courses"][0]
    course["name"] = "旧课程"
    course["class_links"][0]["class_"].update(name="旧班级", grade=3)
    inputs["teachers"][0]["name"] = "旧监考"
    inputs["classrooms"] = [{"id": 31, "name": "旧教室", "capacity": 36}]
    e = snapshot["exams"][0]
    e.pop("course_name")
    e["teachers"][0].pop("teacher_name")
    room = e["classrooms"][0]
    room.update(classroom_name=None, capacity=None, student_count=None)
    room["class_assignments"][0].pop("class_name")
    version.data_snapshot = json.dumps(snapshot)
    version.inputs_snapshot = json.dumps(inputs)
    await db_session.flush()
    wb = load_workbook(BytesIO(await export_excel(db_session, draft_id)))
    notice = list(wb["班级通知表"].values)[1]
    assert notice[:2] == ("旧班级", 3)
    assert notice[5:] == ("旧课程", "B", "旧教室", 12)
    assert wb[STATS]["D3"].value == "旧监考"


async def test_read_error_does_not_expose_driver_details(db_session, monkeypatch):
    async def unavailable(*args, **kwargs):
        raise SQLAlchemyError("driver detail")

    monkeypatch.setattr(db_session, "get", unavailable)
    with pytest.raises(HTTPException) as refusal:
        await export_json(db_session, 1)
    assert refusal.value.status_code == 409 and "driver detail" not in refusal.value.detail


async def test_cell_types_and_sql_literals_in_historical_text(db_session, published_schedule):
    version = await db_session.get(ScheduleVersion, published_schedule)
    snapshot = json.loads(version.data_snapshot)
    frozen = json.loads(version.inputs_snapshot)
    row = snapshot["exams"][0]
    row["course_name"] = "=1+2"
    row["classrooms"][0]["classroom_name"] = "@东楼"
    row["classrooms"][0]["class_assignments"][0]["class_name"] = "+一班"
    row["teachers"][0]["teacher_name"] = frozen["teachers"][0]["name"] = "=甲"
    group = "O'Brien\\东楼\n备注"
    row["teachers"][1]["patrol_group_name"] = group
    version.data_snapshot = json.dumps(snapshot)
    version.inputs_snapshot = json.dumps(frozen)
    await db_session.flush()
    wb = load_workbook(BytesIO(await export_excel(db_session, published_schedule)))
    for sheet in wb:
        assert not any(cell.data_type == "f" for row in sheet for cell in row)
    assert wb["排考总览表"]["B2"].value == "=1+2"
    assert wb["考场签到表"]["A2"].value == "@东楼"
    assert wb["班级通知表"]["A2"].value == "+一班"
    assert wb[STATS]["D3"].value == "=甲" and wb[STATS]["D3"].data_type == "s"
    sql = await export_sql(db_session, published_schedule)
    assert "E'O''Brien\\\\东楼\\n备注'" in sql
    assert "NOT EXISTS (SELECT FROM schedule_versions)" in sql
    assert "NOT EXISTS (SELECT FROM exams)" in sql
    assert "FROM classes WHERE id IN (21, 22)" in sql
    assert "CAST('2026-06-01' AS date)" in sql
    assert sql.index("CHECK (ok)") < sql.index("INSERT INTO exams ")


@pytest.mark.parametrize(
    "corrupt",
    [
        lambda e: e.update(exam_label="C"),
        lambda e: e.update(course_id="71"),
        lambda e: e.update(course_name="失效\x0b课程"),
        lambda e: e.pop("end_time"),
        lambda e: e["teachers"][0].pop("role"),
        lambda e: e["teachers"][0].update(role="unknown"),
        lambda e: e["classrooms"][0].pop("classroom_name"),
        lambda e: e["classrooms"][0].update(student_count=20),
        lambda e: e["classrooms"][0]["class_assignments"][0].pop("student_count"),
        lambda e: e["classrooms"][0].update(class_ids=[22]),
    ],
)
async def test_inconsistent_snapshot_never_falls_back_to_live_tables(
    db_session, published_schedule, corrupt
):
    version = await db_session.get(ScheduleVersion, published_schedule)
    snapshot = snapshot_for_test()
    corrupt(snapshot["exams"][0])
    version.data_snapshot = json.dumps(snapshot)
    await db_session.flush()
    for exporter in (export_excel, export_json, export_teacher_stats_excel, export_sql):
        with pytest.raises(HTTPException) as refusal:
            await exporter(db_session, published_schedule)
        assert refusal.value.status_code == 409
    assert (await export_json(db_session))["exams"][0]["id"] == 61


@pytest.mark.parametrize("drift", ["workload", "period"])
async def test_two_periods_export_and_projection_drift(client, db_session, period, drift):
    first = (await generate(client))["version_id"]
    draft = await export_json(db_session, first)
    await switch(client, first, 0)
    other_period = await calendar(client, "2026-09-07")
    second = (await generate(client, period_id=other_period))["version_id"]
    await switch(client, second, 1)
    current = await export_json(db_session)
    archived = await export_json(db_session, first)
    assert current["version_id"] == second and current["period_id"] == other_period
    assert archived["version_id"] == first and archived["period_id"] == period
    assert archived["version_status"] == "archived"
    for key in ("exams", "teacher_workload", "patrol_teachers"):
        assert archived[key] == draft[key]
    assert all(e["time_slot"]["exam_date"].startswith("2026-09") for e in current["exams"])
    assert all(e["time_slot"]["exam_date"].startswith("2026-06") for e in archived["exams"])
    if drift == "workload":
        teacher = await db_session.scalar(select(Teacher).where(Teacher.current_slots > 0))
        teacher.current_slots += 1
    else:
        sid = current["exams"][0]["time_slot"]["id"]
        slot = await db_session.get(TimeSlot, sid)
        slot.period_id = period
    await db_session.commit()
    for fmt in ("json", "sql", "excel", "teacher-stats"):
        refusal = await client.get(f"{API}/{fmt}")
        assert refusal.status_code == 409 and "content-disposition" not in refusal.headers
    assert (await export_json(db_session, second))["version_id"] == second
    assert not await db_session.scalar(
        select(func.count()).select_from(AuditLog).where(AuditLog.action == "export_data")
    )


async def test_changed_frozen_inputs_cancel_download(client, db_session, period):
    vid = (await generate(client))["version_id"]
    version = await db_session.get(ScheduleVersion, vid)
    inputs = json.loads(version.inputs_snapshot)
    inputs["teachers"][0]["name"] = "修改后的教师名"
    version.inputs_snapshot = json.dumps(inputs)
    await db_session.commit()
    for fmt in ("json", "sql", "excel", "teacher-stats"):
        response = await client.get(f"{API}/{fmt}", params={"version_id": vid})
        assert response.status_code == 409
        assert "content-disposition" not in response.headers
    assert not await db_session.scalar(
        select(func.count()).select_from(AuditLog).where(AuditLog.action == "export_data")
    )
