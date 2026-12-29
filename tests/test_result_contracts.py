"""逐项比对结果接口的 OpenAPI、现行资料与历史快照。"""

import json

from fastapi.encoders import jsonable_encoder

from app.main import app
from app.models import ScheduleVersion
from app.models.exam import ExamStatus
from app.services.result_data import read_exams, result_source
from tests import test_period_results
from tests.test_period_results import data

history = test_period_results.history


def test_result_routes_expose_nested_models():
    spec = app.openapi()
    models = spec["components"]["schemas"]
    routes = {
        "/": "ExamList",
        "/{exam_id}": "ExamDetail",
        "/overview/matrix": "OverviewMatrixResponse",
        "/classrooms/matrix": "ClassroomMatrixResponse",
        "/patrol/matrix": "PatrolMatrixResponse",
        "/teachers/gantt": "TeacherGanttResponse",
        "/teachers/day-distribution": "TeacherDayDistributionResponse",
        "/classes/{class_id}/schedule": "ClassScheduleResponse",
        "/classes/batch-schedule": "BatchClassScheduleResponse",
        "/courses/{course_id}/detail": "CourseExamsResponse",
        "/{course_id}/exams": "CourseExamsResponse",
    }
    for path, model in routes.items():
        route = spec["paths"][f"/api/exams{path}"]["get"]
        response = route["responses"]["200"]["content"]["application/json"]["schema"]
        wrapper = models[response["$ref"].split("/")[-1]]
        assert wrapper["properties"]["data"]["$ref"] == f"#/components/schemas/{model}"
        params = {p["name"] for p in route["parameters"]}
        assert {"period_id", "version_id"} <= params
    nested = models["OverviewMatrixResponse"]["properties"]["matrix"]
    event = nested["additionalProperties"]["additionalProperties"]["items"]
    assert event["$ref"] == "#/components/schemas/OverviewExam"
    assert models["TeacherGanttItem"]["properties"]["events"]["items"]["$ref"].endswith(
        "/TeacherEvent"
    )


async def test_current_and_pending_exam_preserve_all_fields(client, db_session, sample_exam):
    for status in (ExamStatus.SCHEDULED, ExamStatus.PENDING):
        if status == ExamStatus.PENDING:
            sample_exam.time_slot_id = None
            sample_exam.status = status
            await db_session.flush()
        (row,) = await read_exams(db_session, await result_source(db_session), status=status)
        listed = data(await client.get("/api/exams/", params={"status": status.value}))
        detail = data(await client.get(f"/api/exams/{row['id']}"))
        assert listed["items"] == [detail] == [jsonable_encoder(row)]
        assert "created_at" in detail and "updated_at" in detail
        if status == ExamStatus.PENDING:
            assert detail["slot_code"] is detail["time_slot_id"] is None
            assert detail["time_slot"]["day_of_week"] is None


async def test_historical_exam_fields_in_all_views(client, db_session, history):
    rows = await read_exams(db_session, await result_source(db_session, **history))

    async def read(path):
        return data(await client.get(f"/api/exams/{path}", params=history))

    assert (await read(""))["items"] == rows
    detail = await read("1")
    assert detail == rows[0] and "created_at" not in detail and "updated_at" not in detail
    course = await read("1/exams")
    assert course == await read("courses/1/detail")
    assert course["exams"] == [detail] and course["ab_analysis"] is None
    overview = (await read("overview/matrix"))["matrix"]["2026-06-01"]["T1"][0]
    assert overview["classrooms"] == detail["classrooms"]
    assert overview["teachers"] == detail["teachers"]
    patrol = (await read("patrol/matrix"))["matrix"]["2026-06-01"]["T1"][0]
    post = detail["patrol_teachers"][0]
    assert {k: patrol[k] for k in post} == post and patrol["patrol_group_name"] == "东楼"
    rooms = (await read("classrooms/matrix"))["matrix"]["旧考场"]["2026-06-01-T1"]
    assert rooms[0]["class_names"] == ["旧班级"] and rooms[0]["teacher_names"] == ["旧监考"]
    gantt = (await read("teachers/gantt"))["teachers"]
    event = next(t for t in gantt if t["teacher_id"] == 22)["events"][0]
    assert event["assigned_classroom"] is None and event["patrol_group_name"] == "东楼"
    assert event["room_details"] == [
        {"classroom": "旧考场", "student_count": 30, "class_names": ["旧班级"]}
    ]
    counts = (await read("teachers/day-distribution"))["teachers"]
    assert counts[1]["unique_days_count"] == 2 and counts[1]["patrol_count"] == 3
    group = await read("classes/91/schedule")
    assert group["grade"] is None and group["exams"][0]["teacher_names"] == ["旧监考"]
    assert (await read("classes/batch-schedule"))["classes"] == [group]


async def test_older_course_with_partial_roster_and_ab_papers(client, db_session, history):
    old = await db_session.get(ScheduleVersion, history["version_id"])
    frozen = json.loads(old.inputs_snapshot)
    frozen["courses"] = [{"id": 1}]
    frozen["teachers"][0].pop("max_slots")
    snapshot = json.loads(old.data_snapshot)
    first, second = snapshot["exams"][:2]
    first["exam_label"] = "A"
    second.update(course_id=1, course_name=first["course_name"], exam_label="B")
    old.data_snapshot, old.inputs_snapshot = json.dumps(snapshot), json.dumps(frozen)
    await db_session.commit()
    course = data(await client.get("/api/exams/1/exams", params=history))
    assert course["course_type"] == "public" and course["needs_ab"]
    assert course["ab_analysis"] == {
        "a_exam_id": 1,
        "b_exam_id": 2,
        "a_student_count": 30,
        "b_student_count": 30,
        "a_time_slot": "2026-06-01-T1",
        "b_time_slot": "2026-06-01-T2",
        "balance": "均衡",
    }
    assert course["exams"][0]["fixed_teachers"][0]["max_slots"] is None
