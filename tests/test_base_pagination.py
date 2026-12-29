"""基础资料分页、统计和查询范围回归。"""

import pytest
from sqlalchemy import event

from app.models import ExamClassroomClass


async def page(client, entity, **params):
    response = await client.get(f"/api/{entity}/", params=params)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def test_summary_covers_matching_rows_not_only_current_page(
    client, sample_teachers, sample_classrooms, sample_courses
):
    teachers = await page(client, "teachers", search="教师03", skip=7, limit=2)
    assert teachers["total"] == 10
    assert teachers["stats"] == {"full_time": 6, "part_time": 4}
    assert [row["name"] for row in teachers["items"]] == ["教师037", "教师038"]
    replay = await page(client, "teachers", skip=7, limit=2, search="教师03", all=True)
    assert len(replay["items"]) == 10 and replay["stats"] == teachers["stats"]

    rooms = await page(client, "classrooms", building="A楼", skip=1, limit=1)
    assert rooms["total"] == 4 and len(rooms["items"]) == 1
    assert rooms["stats"] == {"total_capacity": 220}
    missing = await page(client, "classrooms", search="不存在")
    assert missing["total"] == 0 and missing["stats"]["total_capacity"] == 0

    courses = await page(client, "courses", course_type="major", skip=9, limit=1)
    assert courses["items"] == []
    assert courses["total"] == 9
    assert courses["stats"] == {"public": 0, "major": 9, "needs_ab": 3}


async def test_assigned_slots_excludes_inactive_and_unassigned_courses(
    client, db_session, sample_courses
):
    first, second, third = sample_courses[:3]
    second.is_active = False
    third.dept_assigned_time_slot_id = None
    await db_session.commit()
    response = await client.get("/api/courses/assigned-slots")
    assert response.status_code == 200
    assert response.json()["data"]["items"] == [
        {
            "id": first.id,
            "name": first.name,
            "dept_assigned_date": first.dept_assigned_date,
            "dept_assigned_time_slot_id": first.dept_assigned_time_slot_id,
            "needs_ab": first.needs_ab,
        }
    ]


async def test_paged_options_respect_class_and_student_filters(
    client, sample_classes, sample_students
):
    group = sample_classes[0]
    majors = await page(client, "majors", skip=2, limit=2)
    assert majors["total"] == 5
    assert [item["name"] for item in majors["items"]] == ["信息安全", "数据科学"]
    assert not (await page(client, "classes", search="计算机"))["items"]
    classes = await page(
        client, "classes", include_major=True, search="计算机", grade=1, skip=2, limit=2
    )
    assert classes["total"] == 4
    assert [item["name"] for item in classes["items"]] == ["班级11", "班级16"]
    match = await page(client, "classes", exact_name="班级11", grade=1, limit=1)
    assert match["total"] == 1 and match["items"] == classes["items"][:1]
    assert not (await page(client, "classes", exact_name="班级1%", grade=1))["items"]
    assert not (await page(client, "classes", exact_name="班级11", grade=2))["items"]
    students = await page(client, "students", class_id=group.id, skip=20, limit=10)
    assert students["total"] == 25 and len(students["items"]) == 5
    assert all(s["class_name"] == group.name and s["grade"] == 1 for s in students["items"])
    tail = await page(client, "students", skip=990, limit=10)
    assert tail["total"] == 1000 and tail["items"][-1]["name"] == "学生1000"
    number = sample_students[-1].student_no
    by_number = await page(client, "students", search=number, limit=10)
    assert by_number["total"] == 1 and by_number["items"] == [tail["items"][-1]]


async def test_slot_page_preserves_calendar_and_template_scope(client, sample_time_slots):
    result = await client.post(
        "/api/time-slots/generate", json={"start_date": "2026-06-01", "weeks": 2}
    )
    assert result.status_code == 200
    period = result.json()["data"]["period_id"]
    whole = await page(client, "time-slots", period_id=period)
    assert whole["total"] == len(whole["items"]) == 60
    window = await page(client, "time-slots", period_id=period, skip=10, limit=10)
    assert window["total"] == 60 and window["items"] == whole["items"][10:20]
    for keyword, expected in (("周一", 12), ("2026-06-08", 4), ("t1", 15), ("模板", 20)):
        filtered = await page(client, "time-slots", period_id=period, search=keyword, limit=2)
        assert len(filtered["items"]) == 2 and filtered["total"] == expected
    templates = await page(client, "time-slots", templates_only=True)
    assert templates["period_id"] is None and templates["total"] == 20
    assert all(item["exam_date"] is None for item in templates["items"])
    mixed = await client.get(f"/api/time-slots/?templates_only=true&period_id={period}")
    assert mixed.status_code == 422


@pytest.mark.parametrize("invalid", ["skip=-1", "limit=0", "limit=10001"])
async def test_invalid_pagination(client, invalid):
    for entity in ("teachers", "students", "time-slots", "courses", "classes", "majors", "classrooms"):
        assert (await client.get(f"/api/{entity}/?{invalid}")).status_code == 422


async def test_page_queries_load_only_required_relations(
    client, db_session, engine, sample_course_classes, sample_exam, sample_classes
):
    room = sample_exam.classroom_assignments[0]
    db_session.add(
        ExamClassroomClass(
            exam_classroom_id=room.id, class_id=sample_classes[0].id, student_count=20
        )
    )
    await db_session.commit()
    statements = []

    def record(_conn, _cursor, sql, *_args):
        if sql.lstrip().upper().startswith("SELECT"):
            statements.append(sql)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        for entity, maximum in (
            ("teachers", 2), ("classrooms", 2), ("students", 2), ("classes", 2),
            ("majors", 2), ("courses", 6), ("time-slots", 5),
        ):
            db_session.expunge_all()
            statements.clear()
            data = await page(client, entity, limit=10)
            assert 2 <= len(statements) <= maximum, (entity, statements)
            # 学生、班级和专业分页查询不应级联加载其他列表或全部学生。
            if entity != "students":
                assert not any("FROM students" in sql for sql in statements)
            if entity == "courses":
                course = data["items"][0]
                assert course["schedule_status"] == "partial"
                assert course["exam_count"] == 1 and course["scheduled_class_count"] == 1
                assert course["linked_class_count"] == 40
                assert len(course["scheduled_time_slots"]) == 1
            if entity == "time-slots":
                assert data["items"][0]["exam_count"] == 1
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)
