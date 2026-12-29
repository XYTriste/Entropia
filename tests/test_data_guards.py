"""时段、考表和基础数据保护。使用启用外键的 SQLite 内存库。"""

from datetime import date

import pytest
from sqlalchemy import select, text

from app.models import (
    AuditLog,
    Base,
    Course,
    CourseClass,
    Exam,
    PatrolTeacher,
    ScheduleConfig,
    TimeSlot,
)
from app.models.schedule_version import ScheduleVersionStatus
from tests.factories import AuditLogFactory, ScheduleVersionFactory, StudentFactory, TimeSlotFactory

IMPORT = "/api/import-export"
RESET = f"{IMPORT}/init-time-slots"
CLEAR = f"{IMPORT}/clear-data"
GENERATE = "/api/time-slots/generate"
WEEK = {"start_date": "2026-06-01", "weeks": 1}


async def snapshot(db):
    """直接读取各表的所有列，避免 ORM 缓存掩盖级联删除或外键置空。"""
    return {
        table.name: (await db.execute(select(table).order_by(table.c.id))).all()
        for table in Base.metadata.sorted_tables
    }


async def assert_rejected(client, db, method, path, *, status=409, **kwargs):
    await db.commit()
    before = await snapshot(db)
    response = await client.request(method, path, **kwargs)
    assert response.status_code == status, response.text
    assert await snapshot(db) == before


async def test_generate_once_and_reuse_without_changing_ids(client, db_session, sample_courses):
    # 公共课已指定模板，不妨碍首次生成实际日期。
    assigned = sample_courses[0].dept_assigned_time_slot_id
    payload = {**WEEK, "weeks": 2}
    first = await client.post(GENERATE, json=payload)
    assert first.status_code == 200, first.text
    items = first.json()["data"]["items"]
    assert len(items) == len({row["id"] for row in items}) == 40
    assert items[0]["exam_date"] == "2026-06-01"
    assert items[-1]["exam_date"] == "2026-06-12"
    before = await snapshot(db_session)
    repeat = await client.post(GENERATE, json=payload)
    assert repeat.json()["data"]["items"] == items
    after = await snapshot(db_session)
    assert after["time_slots"] == before["time_slots"]
    assert after["courses"] == before["courses"]
    assert assigned is not None
    actual_slot = await db_session.scalar(
        select(Course.dept_assigned_time_slot_id).where(Course.id == sample_courses[0].id)
    )
    assert actual_slot == assigned
    await assert_rejected(client, db_session, "POST", GENERATE, json=WEEK)
    await assert_rejected(client, db_session, "POST", RESET)


async def test_fill_templates_keeps_custom_times_ids_and_references(client, db_session):
    slot = TimeSlotFactory(id=85, day_of_week=1, slot_code="T1", start_time="08:55")
    db_session.add(slot)
    await db_session.flush()
    db_session.add(Course(name="公共课", course_type="public", dept_assigned_time_slot_id=slot.id))
    await db_session.commit()
    for count in (19, 0):
        response = await client.post(RESET)
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["inserted_count"] == count
        assert len(data["slots"]) == 20
        assert data["slots"][0]["id"] == 85
        assert data["slots"][0]["start_time"] == "08:55"
        assert await db_session.scalar(select(Course.dept_assigned_time_slot_id)) == 85


async def test_invalid_template_keys_fail_before_writing(client, db_session, sample_time_slots):
    # 行数仍为 20，实际存在重复和缺失的组合。
    sample_time_slots[1].slot_code = "T1"
    await assert_rejected(client, db_session, "POST", GENERATE, json=WEEK)
    await assert_rejected(client, db_session, "POST", RESET)


async def test_protected_schedule_survives_calendar_and_bulk_operations(
    client, db_session, sample_exam, sample_teachers
):
    dated = TimeSlotFactory(day_of_week=1, slot_code="T1", exam_date=date(2026, 6, 1))
    db_session.add(dated)
    await db_session.flush()
    sample_exam.time_slot_id = dated.id
    sample_teachers[2].current_slots = 1
    db_session.add(PatrolTeacher(time_slot_id=dated.id, teacher_id=sample_teachers[2].id))
    for method, path, payload in (
        ("POST", GENERATE, {"start_date": "2026-07-06", "weeks": 2}),
        ("POST", RESET, None),
        ("DELETE", f"/api/time-slots/{dated.id}", None),
        ("POST", f"{IMPORT}/batch-delete/time-slots", {"ids": [dated.id]}),
        ("POST", f"{IMPORT}/batch-delete/courses", {"ids": [sample_exam.course_id]}),
        ("POST", CLEAR, {"confirm": True}),
        ("POST", CLEAR, {"confirm": True, "preserve_audit_logs": False}),
    ):
        await assert_rejected(client, db_session, method, path, json=payload)


@pytest.mark.parametrize("kind", ["exam", "patrol", "draft", "published", "archived"])
async def test_each_kind_of_schedule_protects_data_on_its_own(
    client, db_session, sample_courses, sample_teachers, sample_time_slots, kind
):
    if kind == "exam":
        db_session.add(Exam(course_id=sample_courses[3].id, status="scheduled"))
    elif kind == "patrol":
        # 即使教师缓存场次为零，也要以真实的巡考记录为准。
        db_session.add(
            PatrolTeacher(time_slot_id=sample_time_slots[0].id, teacher_id=sample_teachers[0].id)
        )
    else:
        db_session.add(ScheduleVersionFactory(status=ScheduleVersionStatus(kind)))
    teacher_id = sample_teachers[0].id
    await assert_rejected(client, db_session, "POST", CLEAR, json={"confirm": True})
    await assert_rejected(client, db_session, "POST", RESET)
    await assert_rejected(client, db_session, "POST", GENERATE, json=WEEK)
    await assert_rejected(client, db_session, "DELETE", f"/api/teachers/{teacher_id}")


async def test_single_and_batch_slot_delete_respect_course_and_template(
    client, db_session, sample_time_slots
):
    generated = (await client.post(GENERATE, json=WEEK)).json()["data"]["items"]
    free, assigned = [item["id"] for item in generated[:2]]
    db_session.add(
        Course(name="指定日期", course_type="public", dept_assigned_time_slot_id=assigned)
    )
    for blocked in (sample_time_slots[0].id, assigned):
        await assert_rejected(client, db_session, "DELETE", f"/api/time-slots/{blocked}")
        await assert_rejected(
            client,
            db_session,
            "POST",
            f"{IMPORT}/batch-delete/time-slots",
            json={"ids": [free, blocked]},
        )


async def test_template_import_cannot_bypass_calendar_guard(client, db_session, sample_time_slots):
    assert (await client.post(GENERATE, json=WEEK)).status_code == 200
    template = await client.get(f"{IMPORT}/templates/time-slots")
    assert template.status_code == 200
    await assert_rejected(
        client,
        db_session,
        "POST",
        f"{IMPORT}/import-excel/time-slots",
        files={"file": ("slots.xlsx", template.content)},
    )


async def test_history_protects_course_links_and_deletes(
    client, db_session, sample_classes, sample_courses
):
    group, course = sample_classes[0], sample_courses[3]
    link = CourseClass(course_id=course.id, class_id=group.id, grade=group.grade)
    db_session.add_all([link, ScheduleVersionFactory(status=ScheduleVersionStatus.ARCHIVED)])
    await db_session.commit()
    for method, path, payload in (
        ("DELETE", f"/api/courses/{course.id}/unlink-class/{group.id}", None),
        ("DELETE", f"/api/courses/{course.id}", None),
        ("DELETE", f"/api/classes/{group.id}", None),
        ("POST", f"{IMPORT}/batch-delete/course-classes", {"ids": [link.id]}),
        ("POST", f"{IMPORT}/batch-delete/classes", {"ids": [group.id]}),
    ):
        await assert_rejected(client, db_session, method, path, json=payload)


async def test_clear_requires_explicit_confirmation_and_preserves_audit(
    client, db_session, sample_course_classes, sample_teachers, sample_classrooms
):
    log = AuditLogFactory()
    db_session.add_all(
        [log, ScheduleConfig(id=1), StudentFactory(class_id=sample_course_classes[0].class_id)]
    )
    await db_session.commit()
    log_id = log.id
    await assert_rejected(client, db_session, "POST", CLEAR, status=400, json={})
    await assert_rejected(client, db_session, "POST", CLEAR, status=422, json={"confirm": "yes"})
    await assert_rejected(
        client, db_session, "POST", CLEAR, json={"confirm": True, "preserve_audit_logs": False}
    )

    before = await snapshot(db_session)
    response = await client.post(CLEAR, json={"confirm": True})
    assert response.status_code == 200, response.text
    after = await snapshot(db_session)
    for table in (
        "course_classes",
        "students",
        "classes",
        "courses",
        "majors",
        "teachers",
        "classrooms",
    ):
        assert before[table] and not after[table]
    assert before["time_slots"] == after["time_slots"]
    assert before["schedule_configs"] == after["schedule_configs"]
    assert await db_session.scalar(select(AuditLog.action).where(AuditLog.id == log_id)) == "create"


async def test_clear_rolls_back_all_tables_if_late_delete_fails(
    client, db_session, sample_course_classes, sample_teachers
):
    # 模拟数据库最后几张表仍有额外约束。已执行的课程、班级等删除必须一并回滚。
    await db_session.execute(
        text(
            "CREATE TRIGGER protect_teachers BEFORE DELETE ON teachers "
            "BEGIN SELECT RAISE(ABORT, 'referenced'); END"
        )
    )
    await assert_rejected(client, db_session, "POST", CLEAR, json={"confirm": True})


async def test_batch_and_clear_reject_nonzero_teacher_workload(client, db_session, sample_teachers):
    sample_teachers[1].current_slots = 1
    ids = [teacher.id for teacher in sample_teachers[:2]]
    await assert_rejected(
        client, db_session, "POST", f"{IMPORT}/batch-delete/teachers", json={"ids": ids}
    )
    await assert_rejected(client, db_session, "POST", CLEAR, json={"confirm": True})


async def test_mixed_batch_cannot_delete_students_via_class_cascade(
    client, db_session, sample_classes, sample_majors
):
    db_session.add(StudentFactory(class_id=sample_classes[0].id))
    ids = [group.id for group in sample_classes[:2]]
    major_id = sample_majors[0].id
    await assert_rejected(
        client, db_session, "POST", f"{IMPORT}/batch-delete/classes", json={"ids": ids}
    )
    await assert_rejected(
        client, db_session, "POST", f"{IMPORT}/batch-delete/majors", json={"ids": [major_id]}
    )
