"""保护正式考表、历史版本、监考工作量和巡考数据。所有查询均使用测试内存库。"""

import json
from datetime import date

import pytest
from sqlalchemy import delete, select

from app.models import (
    Course,
    CourseClass,
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    ExamTeacher,
    PatrolTeacher,
    ScheduleVersion,
    Teacher,
    TimeSlot,
)
from app.models.course import CourseType
from app.models.exam_teacher import ExamTeacherRole
from app.models.schedule_version import ScheduleVersionStatus
from tests.factories import ScheduleVersionFactory


async def records(db):
    """逐列比较数据库实际行，避免 ORM 缓存或仅核对行数漏掉内容被替换。"""
    tables = (
        Exam,
        ExamClassroom,
        ExamClassroomClass,
        ExamTeacher,
        PatrolTeacher,
        Teacher,
        TimeSlot,
        ScheduleVersion,
    )
    return {
        model.__tablename__: (
            await db.execute(select(model.__table__).order_by(model.id))
        ).all()
        for model in tables
    }


async def assert_protected(client, db, endpoint, reason, method="POST"):
    await db.commit()
    before = await records(db)
    response = await client.request(method, f"/api/scheduler/{endpoint}")
    assert response.status_code == 409, response.text
    assert reason in response.json()["detail"]
    assert await records(db) == before


@pytest.fixture
async def versions(
    db_session,
    sample_exam,
    sample_time_slots,
    sample_courses,
    sample_classes,
    sample_classrooms,
    sample_teachers,
):
    """构造一份有正式明细的考表、一份历史版本和覆盖全部启用课程的候选草稿。"""
    course, group, room = sample_courses[0], sample_classes[0], sample_classrooms[0]
    for other in sample_courses[1:]:
        other.is_active = False
    slot = sample_time_slots[0]
    slot.exam_date = date(2026, 6, 1)
    group.student_count = 50
    sample_exam.exam_label = None
    db_session.add(
        CourseClass(course_id=course.id, class_id=group.id, grade=group.grade)
    )
    db_session.add(
        ExamClassroomClass(
            exam_classroom_id=sample_exam.classroom_assignments[0].id,
            class_id=group.id,
            student_count=group.student_count,
        )
    )
    patrols = sample_teachers[2:4]
    for teacher in patrols:
        db_session.add(PatrolTeacher(time_slot_id=slot.id, teacher_id=teacher.id))
        db_session.add(
            ExamTeacher(
                exam_id=sample_exam.id,
                teacher_id=teacher.id,
                role=ExamTeacherRole.PATROL,
            )
        )
        teacher.current_slots = 1
    snapshot = {
        "scope": {"strategy": "full", "course_ids": None},
        "success": True,
        "violations": [],
        "exams": [
            {
                "exam_id": sample_exam.id,
                "course_id": course.id,
                "exam_label": None,
                "time_slot_id": slot.id,
                "exam_date": slot.exam_date.isoformat(),
                "slot_code": slot.slot_code,
                "classrooms": [
                    {
                        "classroom_id": room.id,
                        "student_count": group.student_count,
                        "class_assignments": [
                            {"class_id": group.id, "student_count": group.student_count}
                        ],
                    }
                ],
                "teachers": [
                    {"teacher_id": t.id, "role": "fixed", "classroom_id": room.id}
                    for t in sample_teachers[:2]
                ]
                + [
                    {"teacher_id": t.id, "role": "patrol", "classroom_id": None}
                    for t in patrols
                ],
            }
        ],
        "patrol_teachers": [
            {"time_slot_id": slot.id, "teacher_ids": [t.id for t in patrols]}
        ],
    }
    versions = {
        status.value: ScheduleVersionFactory(
            status=status, data_snapshot=json.dumps(snapshot)
        )
        for status in ScheduleVersionStatus
    }
    db_session.add_all(versions.values())
    await db_session.commit()
    return versions


@pytest.mark.parametrize("status", ["published", "archived", "draft"])
async def test_rollback_disabled(client, db_session, versions, status):
    await assert_protected(
        client, db_session, f"rollback/{versions[status].id}", "回滚已停用"
    )


@pytest.mark.parametrize("status", ["published", "archived"])
async def test_protect_history(client, db_session, versions, status):
    version_id = versions[status].id
    await assert_protected(
        client, db_session, f"versions/{version_id}", "不可删除", "DELETE"
    )
    await assert_protected(client, db_session, f"apply/{version_id}", "不能重新应用")


async def test_only_draft_can_be_deleted(client, db_session, versions):
    before = await records(db_session)
    draft_id = versions["draft"].id
    response = await client.delete(f"/api/scheduler/versions/{draft_id}")
    assert response.status_code == 200
    assert response.json()["data"] == {"deleted_exams": 0}
    before["schedule_versions"] = [
        v for v in before["schedule_versions"] if v.id != draft_id
    ]
    assert await records(db_session) == before
    assert (
        await client.delete(f"/api/scheduler/versions/{draft_id}")
    ).status_code == 404


@pytest.mark.parametrize("raw", [None, "{", "null", "[]", '{"success":NaN}'])
async def test_bad_snapshot_cannot_publish_or_break_history(
    client, db_session, versions, raw
):
    draft = versions["draft"]
    draft.data_snapshot = raw
    await db_session.commit()
    detail = await client.get(f"/api/scheduler/versions/{draft.id}")
    assert detail.status_code == 200
    assert detail.json()["data"]["snapshot"] is None
    listing = await client.get("/api/scheduler/versions")
    assert listing.status_code == 200
    assert listing.json()["data"]["total"] == 3
    await assert_protected(client, db_session, f"apply/{draft.id}", "快照缺失或损坏")


@pytest.mark.parametrize(
    "path,value,reason",
    [
        (("exams",), [], "空考表"),
        (("scope",), None, "旧快照"),
        (("scope", "strategy"), "major_only", "局部"),
        (("scope", "course_ids"), [1], "局部"),
        (("success",), False, "排考未成功"),
        (("violations",), ["教师缺额"], "约束问题"),
        (("exams", 0, "time_slot_id"), True, "无效"),
        (("exams", 0, "course_id"), 99999, "课程"),
        (("exams", 0, "exam_label"), "A", "分卷"),
        (("exams", 0, "exam_date"), "2026-06-08", "日期"),
        (("exams", 0, "classrooms"), [], "考场缺失"),
        (("exams", 0, "classrooms", 0, "class_assignments"), [], "班级明细"),
        (
            ("exams", 0, "classrooms", 0, "class_assignments", 0, "class_id"),
            99999,
            "班级或考生人数",
        ),
        (("exams", 0, "teachers"), [], "固定监考"),
        (("exams", 0, "teachers", 0, "teacher_id"), 99999, "固定监考"),
        (("patrol_teachers",), [], "巡考记录"),
    ],
)
async def test_reject_incomplete_draft(
    client, db_session, versions, path, value, reason
):
    draft = versions["draft"]
    snapshot = json.loads(draft.data_snapshot)
    nested = snapshot
    for field in path[:-1]:
        nested = nested[field]
    nested[path[-1]] = value
    draft.data_snapshot = json.dumps(snapshot)
    await assert_protected(client, db_session, f"apply/{draft.id}", reason)


@pytest.mark.parametrize(
    "resource,reason",
    [
        ("course", "启用课程"),
        ("class", "班级或考生人数"),
        ("room", "容量不足"),
        ("teacher", "固定监考"),
    ],
)
async def test_recheck_live_data(
    client,
    db_session,
    versions,
    resource,
    reason,
    sample_courses,
    sample_classes,
    sample_classrooms,
    sample_teachers,
):
    if resource == "course":
        sample_courses[1].is_active = True
    elif resource == "class":
        sample_classes[0].student_count += 1
    elif resource == "room":
        sample_classrooms[0].capacity -= 1
    else:
        sample_teachers[0].is_active = False
    await assert_protected(client, db_session, f"apply/{versions['draft'].id}", reason)


async def test_snapshot_cannot_approve_itself(client, db_session, versions):
    draft = versions["draft"]
    snapshot = json.loads(draft.data_snapshot)
    snapshot.update(validation_status="verified", publishable=True)
    draft.data_snapshot = json.dumps(snapshot)
    await db_session.commit()
    detail = (await client.get(f"/api/scheduler/versions/{draft.id}")).json()["data"]
    assert detail["validation_status"] == "unverified"
    assert detail["publishable"] is False
    await assert_protected(client, db_session, f"apply/{draft.id}", "尚无独立")


@pytest.fixture
async def full_inputs(
    client,
    db_session,
    sample_classes,
    sample_classrooms,
    sample_teachers,
    sample_time_slots,
):
    course = Course(name="新课", course_type=CourseType.MAJOR)
    db_session.add(course)
    await db_session.flush()
    group = sample_classes[0]
    db_session.add(
        CourseClass(course_id=course.id, class_id=group.id, grade=group.grade)
    )
    await db_session.commit()
    generated = await client.post(
        "/api/time-slots/generate", json={"start_date": "2026-06-01", "weeks": 1}
    )
    assert generated.status_code == 200, generated.text


async def test_recheck_inputs_before_saving_draft(
    client, db_session, full_inputs, monkeypatch
):
    # 模拟求解结束、保存前关联资料已消失，拒绝保存过期草稿。
    async def remove_links(db, *, exclusive):
        assert exclusive
        await db.execute(
            delete(CourseClass).execution_options(synchronize_session=False)
        )

    monkeypatch.setattr("app.routers.scheduler.lock_schedule_inputs", remove_links)
    response = await client.post("/api/scheduler/run", json={})
    assert response.status_code == 200
    job = response.json()["data"]
    assert job["status"] == "failed"
    assert "基础资料已删除" in job["error"]
    assert await db_session.scalar(select(ScheduleVersion.id)) is None


async def test_full_run_stays_draft(client, db_session, full_inputs):
    response = await client.post("/api/scheduler/run", json={})
    assert response.status_code == 200
    job = response.json()["data"]
    assert job["status"] == "completed", job
    result = job["result"]
    assert result["validation_status"] == "unverified"
    assert result["publishable"] is False
    version_id = result["version_id"]
    await assert_protected(client, db_session, f"apply/{version_id}", "尚无独立")
    assert (
        await db_session.get(ScheduleVersion, version_id)
    ).status == ScheduleVersionStatus.DRAFT


@pytest.mark.parametrize(
    "request_body, message",
    [
        ({"exam_start_date": "2026-07-06"}, "已有日历"),
        ({"exam_weeks": 2}, "已有日历"),
        ({"strategy": "public_only"}, "没有可排课程"),
    ],
)
async def test_do_not_use_old_dates_or_empty_filter(
    client, db_session, full_inputs, request_body, message
):
    before = await records(db_session)
    job = (await client.post("/api/scheduler/run", json=request_body)).json()["data"]
    assert job["status"] == "failed" and message in job["error"]
    assert await records(db_session) == before


async def test_do_not_accept_incomplete_calendar_with_correct_row_count(
    client, db_session, full_inputs
):
    slot = await db_session.scalar(
        select(TimeSlot).where(TimeSlot.exam_date.is_not(None), TimeSlot.slot_code == "T1")
    )
    slot.slot_code = "T2"
    await db_session.commit()
    job = (await client.post("/api/scheduler/run", json={})).json()["data"]
    assert job["status"] == "failed" and "重复" in job["error"]
    assert await db_session.scalar(select(ScheduleVersion.id)) is None
