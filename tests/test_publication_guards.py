"""保护正式考表、历史版本、监考工作量和巡考数据。所有查询均使用测试内存库。"""

import json
from datetime import date

import pytest
from sqlalchemy import delete, select, update

from app.models import (
    Class,
    Classroom,
    Student,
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
        model.__tablename__: (await db.execute(select(model.__table__).order_by(model.id))).all()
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
    db_session.add(CourseClass(course_id=course.id, class_id=group.id, grade=group.grade))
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
                + [{"teacher_id": t.id, "role": "patrol", "classroom_id": None} for t in patrols],
            }
        ],
        "patrol_teachers": [{"time_slot_id": slot.id, "teacher_ids": [t.id for t in patrols]}],
    }
    versions = {
        status.value: ScheduleVersionFactory(status=status, data_snapshot=json.dumps(snapshot))
        for status in ScheduleVersionStatus
    }
    db_session.add_all(versions.values())
    await db_session.commit()
    return versions


@pytest.mark.parametrize("status", ["published", "archived", "draft"])
async def test_rollback_disabled(client, db_session, versions, status):
    await assert_protected(client, db_session, f"rollback/{versions[status].id}", "回滚已停用")


@pytest.mark.parametrize("status", ["published", "archived"])
async def test_protect_history(client, db_session, versions, status):
    version_id = versions[status].id
    await assert_protected(client, db_session, f"versions/{version_id}", "不可删除", "DELETE")
    await assert_protected(client, db_session, f"apply/{version_id}", "不能重新应用")


async def test_only_draft_can_be_deleted(client, db_session, versions):
    before = await records(db_session)
    draft_id = versions["draft"].id
    response = await client.delete(f"/api/scheduler/versions/{draft_id}")
    assert response.status_code == 200
    assert response.json()["data"] == {"deleted_exams": 0}
    before["schedule_versions"] = [v for v in before["schedule_versions"] if v.id != draft_id]
    assert await records(db_session) == before
    assert (await client.delete(f"/api/scheduler/versions/{draft_id}")).status_code == 404


@pytest.mark.parametrize("raw", [None, "{", "null", "[]", '{"success":NaN}'])
async def test_bad_snapshot_cannot_publish_or_break_history(client, db_session, versions, raw):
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
async def test_reject_incomplete_draft(client, db_session, versions, path, value, reason):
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
    snapshot.update(
        validation_status="passed", publishable=True, validation={"valid": True, "issues": []}
    )
    draft.data_snapshot = json.dumps(snapshot)
    await db_session.commit()
    detail = (await client.get(f"/api/scheduler/versions/{draft.id}")).json()["data"]
    assert detail["validation_status"] == "unverified"
    assert detail["validation"] is None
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
    db_session.add(CourseClass(course_id=course.id, class_id=group.id, grade=group.grade))
    await db_session.commit()
    generated = await client.post(
        "/api/time-slots/generate", json={"start_date": "2026-06-01", "weeks": 1}
    )
    assert generated.status_code == 200, generated.text


async def test_recheck_inputs_before_saving_draft(client, db_session, full_inputs, monkeypatch):
    # 模拟求解结束、保存前关联资料已消失，拒绝保存过期草稿。
    async def remove_links(db, *, exclusive):
        assert exclusive
        await db.execute(delete(CourseClass).execution_options(synchronize_session=False))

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
    assert result["validation_status"] == "passed"
    assert result["validation"] == {"valid": True, "issues": []}
    assert result["publishable"] is False
    version_id = result["version_id"]
    await assert_protected(client, db_session, f"apply/{version_id}", "发布前复核")
    assert (await db_session.get(ScheduleVersion, version_id)).status == ScheduleVersionStatus.DRAFT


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


async def test_cannot_keep_validation_after_snapshot_edit(client, db_session, full_inputs):
    result = (await client.post("/api/scheduler/run", json={})).json()["data"]["result"]
    version = await db_session.get(ScheduleVersion, result["version_id"])
    snapshot = json.loads(version.data_snapshot)
    assert snapshot["validation"]["valid"]
    snapshot["exams"][0]["teachers"] = []
    version.data_snapshot = json.dumps(snapshot)
    await db_session.commit()
    detail = (await client.get(f"/api/scheduler/versions/{version.id}")).json()["data"]
    assert detail["validation_status"] == "unverified" and detail["validation"] is None
    assert detail["publishable"] is False
    await assert_protected(client, db_session, f"apply/{version.id}", "监考")


async def test_failed_draft_reports_deficit_without_writing_exams(client, db_session, full_inputs):
    await db_session.execute(update(Teacher).values(is_active=False))
    await db_session.commit()
    job = (await client.post("/api/scheduler/run", json={})).json()["data"]
    assert job["status"] == "completed_with_violations", job
    result = job["result"]
    assert result["validation_status"] == "failed"
    assert not result["success"] and not result["publishable"]
    assert result["validation"]["valid"] is False
    issue = result["validation"]["issues"][0]
    assert issue["code"] == "INSUFFICIENT_STAFF" and issue["objects"]["course_id"]
    assert (issue["actual"], issue["required"], issue["severity"]) == (0, 4, "error")
    version_id = result["version_id"]
    detail = (await client.get(f"/api/scheduler/versions/{version_id}")).json()["data"]
    assert detail["validation_status"] == "failed"
    assert detail["validation"] == detail["snapshot"]["validation"] == result["validation"]
    assert (await client.get("/api/scheduler/versions")).json()["data"]["items"][0][
        "validation_status"
    ] == "failed"
    assert (await client.get(f"/api/scheduler/status/{job['job_id']}")).json()["data"] == job
    await assert_protected(client, db_session, f"apply/{version_id}", "未通过硬约束")
    assert await db_session.scalar(select(Exam.id)) is None


@pytest.mark.parametrize("extra", ["duplicate", "unknown", "inactive"])
async def test_reject_incomplete_course_selection(client, db_session, full_inputs, extra):
    course = await db_session.scalar(select(Course))
    other = Course(name="停用", is_active=False)
    db_session.add(other)
    await db_session.commit()
    ids = [course.id, {"duplicate": course.id, "unknown": 777, "inactive": other.id}[extra]]
    job = (await client.post("/api/scheduler/run", json={"course_ids": ids})).json()["data"]
    assert job["status"] == "failed" and "所选课程" in job["error"]
    assert await db_session.scalar(select(ScheduleVersion.id)) is None


@pytest.mark.parametrize(
    "model, change",
    [
        (Classroom, {"capacity": 1}),
        (Class, {"student_count": 100}),
        (Teacher, {"max_slots": 1}),
        (TimeSlot, {"start_time": "09:35"}),
    ],
)
async def test_input_changed_while_solving(
    client, db_session, full_inputs, monkeypatch, model, change
):
    async def edit_input(db, *, exclusive):
        await db.execute(
            update(model).values(**change).execution_options(synchronize_session=False)
        )

    monkeypatch.setattr("app.routers.scheduler.lock_schedule_inputs", edit_input)
    job = (await client.post("/api/scheduler/run", json={})).json()["data"]
    assert job["status"] == "failed" and "变更" in job["error"]
    assert await db_session.scalar(select(ScheduleVersion.id)) is None


async def test_roster_used_in_validation_and_not_saved_in_draft(client, db_session, full_inputs):
    group = await db_session.scalar(
        select(Class).join(CourseClass, Class.id == CourseClass.class_id)
    )
    group.student_count = 1
    db_session.add_all(
        [
            Student(class_id=group.id, name=f"模拟学生{i}", student_no=f"private-number-{i}")
            for i in (1, 2)
        ]
    )
    await db_session.commit()
    result = (await client.post("/api/scheduler/run", json={})).json()["data"]["result"]
    assert result["validation_status"] == "failed"
    assert any(
        i["code"] == "HC-12" and i["actual"] == 1 and i["required"] == 2
        for i in result["validation"]["issues"]
    )
    version = await db_session.get(ScheduleVersion, result["version_id"])
    assert "private-number" not in version.data_snapshot and "模拟学生" not in version.data_snapshot


async def test_strategy_and_applied_limits_captured_in_draft(client, db_session, full_inputs):
    config = {"fixed_teachers_per_room": 2, "patrol_teacher_count_per_slot_pair": 1, "max_days": 3}
    response = await client.put("/api/scheduler/config", json=config)
    assert response.status_code == 200, response.text
    job = (
        await client.post(
            "/api/scheduler/run",
            json={"strategy": "major_only", "fixed_teachers_per_room": 1, "max_days": 2},
        )
    ).json()["data"]
    assert job["status"] == "completed", job
    version = await db_session.get(ScheduleVersion, job["result"]["version_id"])
    context = json.loads(version.data_snapshot)["validation_context"]
    assert context == {
        "schema": 1,
        "course_ids": [await db_session.scalar(select(Course.id))],
        "fixed_teachers_per_room": 1,
        "patrol_teacher_count": 1,
        "max_days": 2,
    }
    await assert_protected(client, db_session, f"apply/{version.id}", "局部")
    assert (
        await client.post("/api/scheduler/run", json={"strategy": "unknown"})
    ).status_code == 422


def test_draft_report_omits_individual_student_identifiers():
    from app.engine.validation import ValidationReport
    from app.services.draft_review import record_review, draft_review

    report = ValidationReport()
    report.error(
        "HC-14", "学生 987654 在同一时段重复安排", 2, 1, student_id=987654, exam_ids=[1, 2]
    )
    snapshot = {"success": False}
    record_review(snapshot, report)
    assert "987654" not in json.dumps(snapshot, ensure_ascii=False)
    assert report.issues[0].objects["student_id"] == 987654
    assert draft_review(snapshot)["validation"]["issues"][0]["objects"] == {"exam_ids": [1, 2]}


async def test_template_ab_maps_to_dated_pair_and_respects_weekday(client, db_session, full_inputs):
    course = await db_session.scalar(select(Course))
    course.course_type = CourseType.PUBLIC
    course.needs_ab = True
    course.dept_assigned_date = 1
    course.dept_assigned_time_slot_id = await db_session.scalar(
        select(TimeSlot.id).where(
            TimeSlot.day_of_week == 1, TimeSlot.slot_code == "T3", TimeSlot.exam_date.is_(None)
        )
    )
    group = await db_session.scalar(select(Class).order_by(Class.id).offset(1))
    db_session.add(CourseClass(course_id=course.id, class_id=group.id, grade=group.grade))
    await db_session.commit()
    job = (await client.post("/api/scheduler/run", json={"strategy": "public_only"})).json()["data"]
    assert job["status"] == "completed", job
    result = job["result"]
    assert result["validation_status"] == "passed" and result["exams_scheduled"] == 1
    version = await db_session.get(ScheduleVersion, result["version_id"])
    exams = json.loads(version.data_snapshot)["exams"]
    assert [(e["exam_label"], e["slot_code"], e["exam_date"]) for e in exams] == [
        ("A", "T3", "2026-06-01"),
        ("B", "T4", "2026-06-01"),
    ]
    course.dept_assigned_date = 2
    await db_session.commit()
    result = (await client.post("/api/scheduler/run", json={})).json()["data"]["result"]
    assert result["validation_status"] == "failed"
    assert result["validation"]["issues"][0]["code"] == "PUBLIC_SLOT_UNAVAILABLE"
