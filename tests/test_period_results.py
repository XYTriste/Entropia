"""核对同一版本在列表、矩阵、班级、教师与仪表盘中的数据口径。"""

import json

import pytest
from sqlalchemy import func, select

from app.models import Course, CourseClass, ExamTeacher, Teacher
from app.models.course import CourseType
from app.models.schedule_version import ScheduleVersionStatus
from tests.factories import ScheduleVersionFactory


def data(response):
    assert response.status_code == 200, response.text
    return response.json()["data"]


@pytest.fixture
async def active(client, full_inputs):
    job = data(await client.post("/api/scheduler/run", json={}))
    assert job["status"] == "completed", job
    version = job["result"]["version_id"]
    assert data(await client.get("/api/kpi/"))["conflict_count"] is None
    return data(
        await client.post(
            f"/api/scheduler/apply/{version}", json={"expected_revision": 0, "reason": "演练"}
        )
    )


async def test_lock_is_scoped_to_version(client, active):
    current = data(await client.get("/api/exams/"))["items"][0]
    assert current["is_locked"] is False and current["period_id"] == active["period_id"]
    eid = current["id"]
    data(
        await client.post(
            "/api/adjustments/set-lock",
            json={
                "exam_id": eid,
                "is_locked": True,
                "expected_revision": active["revision"],
                "reason": "确认场次",
            },
        )
    )
    for params, locked in (({}, True), ({"version_id": active["version_id"]}, False)):
        detail = data(await client.get(f"/api/exams/{eid}", params=params))
        assert detail["is_locked"] is locked
        matrix = data(await client.get("/api/exams/overview/matrix", params=params))["matrix"]
        assert matrix["2026-06-01"]["T1"][0]["is_locked"] is locked
        assert detail["total_students"] == current["total_students"]
        assert detail["time_slot"] == current["time_slot"]
    assert data(await client.get("/api/kpi/"))["validation_status"] == "passed"


async def test_current_kpi_reconciles_teacher_counters_and_active_projection(
    client, db_session, active
):
    total = await db_session.scalar(select(func.sum(Teacher.max_slots)))
    for params in ({}, {"period_id": active["period_id"]}, {"version_id": active["version_id"]}):
        stats = data(await client.get("/api/kpi/", params=params))
        assert stats["validation_status"] == "passed" and stats["conflict_count"] == 0
        assert stats["assigned_teacher_slots"] == 4
        assert stats["teacher_assignment_rate"] == round(400 / total, 1)
    teacher = await db_session.scalar(select(Teacher).where(Teacher.current_slots > 0))
    teacher.current_slots += 1
    await db_session.commit()
    stats = data(await client.get("/api/kpi/"))
    assert stats["validation_status"] == "unverified" and stats["conflict_count"] is None
    assert stats["assigned_teacher_slots"] == 5
    assert stats["teacher_assignment_rate"] == round(500 / total, 1)


async def test_another_period_never_returns_active_exams_or_workload(client, active):
    second = data(
        await client.post(
            "/api/time-slots/generate",
            json={
                "start_date": "2026-07-06",
                "weeks": 1,
                "new_period": True,
            },
        )
    )
    query = {"period_id": second["period_id"]}
    assert data(await client.get("/api/exams/", params=query))["items"] == []
    assert data(await client.get("/api/exams/patrol/matrix", params=query))["matrix"] == {}
    stats = data(await client.get("/api/kpi/", params=query))
    assert stats["assigned_teacher_slots"] == stats["scheduled_exams"] == 0
    assert stats["validation_status"] == "unverified" and stats["conflict_count"] is None
    for path in ("/api/exams/", "/api/exams/overview/matrix", "/api/kpi/"):
        assert (
            await client.get(path, params={**query, "version_id": active["version_id"]})
        ).status_code == 409
        assert (await client.get(path, params={"version_id": 9999})).status_code == 404
        assert (await client.get(path, params={"period_id": 9999})).status_code == 404


@pytest.fixture
async def history(db_session, sample_time_slots):
    """旧版本与当前模板主键相同，日期、教室、班级和教师只存在于该版本。"""
    slots = []
    exams = []
    patrols = []
    for sid, day, code in (
        (1, "2026-06-01", "T1"),
        (2, "2026-06-01", "T2"),
        (3, "2026-06-01", "T3"),
        (4, "2026-06-08", "T1"),
    ):
        slots.append(
            {
                "id": sid,
                "exam_date": day,
                "slot_code": code,
                "day_of_week": 1,
                "start_time": "08:30",
                "end_time": "10:10",
            }
        )
        patrols.append({"time_slot_id": sid, "teacher_ids": [22], "teacher_names": ["旧巡考"]})
        exams.append(
            {
                "exam_id": sid,
                "course_id": sid,
                "course_name": f"旧课程{sid}",
                "course_type": "public",
                "time_slot_id": sid,
                "is_locked": True,
                "classrooms": [
                    {
                        "classroom_id": 70,
                        "classroom_name": "旧考场",
                        "capacity": 40,
                        "student_count": 30,
                        "class_assignments": [
                            {"class_id": 91, "class_name": "旧班级", "student_count": 30}
                        ],
                    }
                ],
                "teachers": [
                    {
                        "teacher_id": 21,
                        "teacher_name": "旧监考",
                        "role": "fixed",
                        "classroom_id": 70,
                    }
                ],
            }
        )
    exams[0]["teachers"].append(
        {"teacher_id": 22, "role": "patrol", "teacher_name": "旧巡考", "patrol_group_name": "东楼"}
    )
    frozen = {
        "slots": slots,
        "teachers": [
            {"id": 21, "name": "旧监考", "max_slots": 5},
            {"id": 22, "name": "旧巡考", "max_slots": 5},
        ],
        "classrooms": [{"id": 70, "name": "旧考场", "capacity": 40}],
    }
    version = ScheduleVersionFactory(
        status=ScheduleVersionStatus.ARCHIVED,
        inputs_snapshot=json.dumps(frozen),
        data_snapshot=json.dumps({"exams": exams, "patrol_teachers": patrols}),
    )
    db_session.add(version)
    await db_session.commit()
    return {"version_id": version.id}


async def test_history_uses_frozen_dates_and_resources_in_all_views(client, history):
    filtered = data(
        await client.get(
            "/api/exams/",
            params={
                **history,
                "date": "2026-06-08",
                "course_type": "common",
                "search": "旧班级",
                "time_slot_id": 4,
            },
        )
    )
    assert filtered["total"] == 1
    item = filtered["items"][0]
    assert item["is_locked"] and item["time_slot"]["slot_code"] == "T1"
    assert item["time_slot"]["exam_date"] == "2026-06-08" and item["total_students"] == 30
    assert (
        data(await client.get("/api/exams/", params={**history, "status": "pending"}))["total"] == 0
    )
    for path in ("courses/4/detail", "4/exams", "classes/91/schedule"):
        record = data(await client.get(f"/api/exams/{path}", params=history))
        assert record["exams"][-1]["exam_date"] == "2026-06-08"
    batch = data(await client.get("/api/exams/classes/batch-schedule", params=history))
    assert batch["classes"][0]["exams"][-1]["exam_date"] == "2026-06-08"
    rooms = data(await client.get("/api/exams/classrooms/matrix", params=history))["matrix"]
    assert rooms["旧考场"]["2026-06-08-T1"][0]["teacher_names"] == ["旧监考"]


async def test_patrol_is_visible_at_each_occupied_slot_and_counted_once_per_half_day(
    client, history
):
    matrix = data(await client.get("/api/exams/patrol/matrix", params=history))["matrix"]
    assert matrix["2026-06-01"]["T1"][0]["patrol_group_name"] == "东楼"
    assert [len(v) for v in matrix["2026-06-01"].values()] == [1, 1, 1, 0]
    assert [len(v) for v in matrix["2026-06-08"].values()] == [1, 0, 0, 0]
    gantt = data(await client.get("/api/exams/teachers/gantt", params=history))["teachers"]
    assert {t["teacher_id"]: len(t["events"]) for t in gantt} == {21: 4, 22: 3}
    teachers = data(await client.get("/api/exams/teachers/day-distribution", params=history))[
        "teachers"
    ]
    assert [(t["fixed_count"], t["patrol_count"], t["unique_days_count"]) for t in teachers] == [
        (4, 0, 2),
        (0, 3, 2),
    ]
    stats = data(await client.get("/api/kpi/", params=history))
    assert stats["assigned_teacher_slots"] == 7 and stats["teacher_assignment_rate"] == 70
    assert stats["student_flow"] == 120 and stats["avg_classroom_load"] == 75
    assert stats["conflict_count"] is None and stats["validation_status"] == "unverified"


async def test_live_patrol_matrix_and_kpi_agree_with_two_week_publication(
    client, db_session, sample_classes, sample_classrooms, sample_teachers, sample_time_slots
):
    slots = data(
        await client.post(
            "/api/time-slots/generate",
            json={
                "start_date": "2026-06-01",
                "weeks": 2,
            },
        )
    )["items"]
    for group, slot in zip(sample_classes, [slots[0], slots[1], slots[20]]):
        course = Course(
            name=f"公共课{slot['id']}",
            course_type=CourseType.PUBLIC,
            dept_assigned_date=1,
            dept_assigned_time_slot_id=slot["id"],
        )
        db_session.add(course)
        await db_session.flush()
        db_session.add(CourseClass(course_id=course.id, class_id=group.id, grade=group.grade))
    await db_session.commit()
    job = data(await client.post("/api/scheduler/run", json={}))
    assert job["status"] == "completed", job
    vid = job["result"]["version_id"]
    data(
        await client.post(
            f"/api/scheduler/apply/{vid}", json={"expected_revision": 0, "reason": "跨周演练"}
        )
    )
    assert await db_session.scalar(select(func.count(ExamTeacher.id))) == 12
    assert await db_session.scalar(select(func.sum(Teacher.current_slots))) == 10
    for params in ({}, {"version_id": vid}):
        stats = data(await client.get("/api/kpi/", params=params))
        assert stats["validation_status"] == "passed" and stats["assigned_teacher_slots"] == 10
        matrix = data(await client.get("/api/exams/patrol/matrix", params=params))["matrix"]
        assert [len(v) for v in matrix["2026-06-01"].values()] == [2, 2, 0, 0]
        assert [len(v) for v in matrix["2026-06-08"].values()] == [2, 0, 0, 0]
        staff = data(await client.get("/api/exams/teachers/day-distribution", params=params))[
            "teachers"
        ]
        assert sum(t["fixed_count"] for t in staff) == 6
        assert sum(t["patrol_count"] for t in staff) == 4


@pytest.mark.parametrize("raw", ["{", '{"exams":[null]}', '{"exams":[{"slot_code":"T9"}]}'])
async def test_unreadable_history_never_falls_back_to_current_exam(
    client, db_session, sample_exam, raw
):
    version = ScheduleVersionFactory(data_snapshot=raw)
    db_session.add(version)
    await db_session.commit()
    query = {"version_id": version.id}
    for path in ("/api/exams/", "/api/exams/overview/matrix", "/api/kpi/"):
        assert (await client.get(path, params=query)).status_code == 409
