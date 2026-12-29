"""独立比较版本前后各表，覆盖发布、跨批次、局部派生、原子失败与回滚。"""

import json
from collections import Counter

import pytest
from fastapi import HTTPException
from sqlalchemy import select, update

from app.models import (
    AuditLog,
    Classroom,
    Course,
    CourseClass,
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    ExamPeriod,
    ExamTeacher,
    PatrolTeacher,
    ScheduleVersion,
    Teacher,
)
from app.models.schedule_version import ScheduleVersionStatus as Status
from app.services.draft_review import record_review
from app.engine.validation import ValidationReport


@pytest.fixture
async def period(
    client, db_session, sample_teachers, sample_classrooms, sample_classes, sample_time_slots
):
    # 两个班分别参加 AB 卷，另有一门课与 A 卷共用一个班级。
    for index, groups in enumerate(([0, 1], [0], [2]), 1):
        course = Course(name=f"课程{index}", needs_ab=index == 1)
        db_session.add(course)
        await db_session.flush()
        for i in groups:
            group = sample_classes[i]
            db_session.add(CourseClass(course_id=course.id, class_id=group.id, grade=group.grade))
    await db_session.commit()
    return await calendar(client, "2026-06-01")


async def calendar(client, start):
    response = await client.post(
        "/api/time-slots/generate", json={"start_date": start, "weeks": 2, "new_period": True}
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]["period_id"]


async def generate(client, **body):
    response = await client.post("/api/scheduler/run", json=body)
    assert response.status_code == 200, response.text
    job = response.json()["data"]
    assert job["status"] == "completed", job
    return job["result"]


async def switch(client, vid, revision, *, rollback=False, expected=200):
    url = "rollback" if rollback else "apply"
    res = await client.post(
        f"/api/scheduler/{url}/{vid}",
        json={"expected_revision": revision, "reason": "模拟期末切换"},
    )
    assert res.status_code == expected, res.text
    return res.json().get("data") if expected == 200 else res.json()["detail"]


async def detail(client, vid):
    return (await client.get(f"/api/scheduler/versions/{vid}")).json()["data"]


async def current(db):
    # 独立按业务字段核对，不依赖投影代码、子表序列号及更新时间。
    r, g, t, p = ExamClassroom, ExamClassroomClass, ExamTeacher, PatrolTeacher
    queries = [
        select(
            Exam.id, Exam.course_id, Exam.exam_label, Exam.time_slot_id, Exam.is_locked, Exam.status
        ),
        select(r.exam_id, r.classroom_id, r.total_students),
        select(r.exam_id, r.classroom_id, g.class_id, g.student_count).join(
            g, g.exam_classroom_id == r.id
        ),
        select(t.exam_id, t.teacher_id, t.classroom_id, t.role, t.patrol_group_name),
        select(p.time_slot_id, p.teacher_id),
        select(Teacher.id, Teacher.current_slots),
    ]
    return [Counter((await db.execute(q)).all()) for q in queries]


async def audit_count(db):
    return len(
        (
            await db.scalars(select(AuditLog.id).where(AuditLog.entity_type == "schedule_version"))
        ).all()
    )


async def test_roundtrip_restores_all_tables_and_loads(client, db_session, period):
    one = await generate(client)
    assert one["publishable"] and one["period_id"] == period
    v1 = one["version_id"]
    initial = (await detail(client, v1))["snapshot"]
    first = await switch(client, v1, 0)
    assert first["revision"] == 1
    original = await current(db_session)
    assert len(original[0]) == 4 and len(original[1]) == 4 and len(original[2]) == 4
    # 同半天的两节按一次巡考计。全场固定岗 8，巡考按有考试的半天另计。
    halves = {(e["exam_date"], e["slot_code"] in ("T1", "T2")) for e in initial["exams"]}
    assert sum(n for _, n in original[-1]) == 8 + 2 * len(halves)
    assert (await switch(client, v1, 0))["replayed"]
    assert await audit_count(db_session) == 1
    two = await generate(client, fixed_teachers_per_room=1)
    assert two["parent_version_id"] == v1 and two["base_revision"] == 1
    v2 = two["version_id"]
    await switch(client, v2, 1)
    assert await current(db_session) != original
    archived = await detail(client, v1)
    assert archived["rollbackable"] and archived["status"] == "archived"
    await switch(client, v1, 1, rollback=True, expected=409)
    assert (await switch(client, v1, 2, rollback=True))["revision"] == 3
    assert (await switch(client, v1, 2, rollback=True))["replayed"]
    assert await current(db_session) == original
    restored = await detail(client, v1)
    assert restored["snapshot"] == initial and restored["active"]
    assert (await detail(client, v2))["status"] == "archived"
    logs = (
        await db_session.scalars(
            select(AuditLog).where(AuditLog.entity_type == "schedule_version").order_by(AuditLog.id)
        )
    ).all()
    assert [l.action for l in logs] == ["publish", "publish", "rollback"]
    assert all(l.operator == "test-admin" and l.reason == "模拟期末切换" for l in logs)
    assert json.loads(logs[-1].old_value)["version_id"] == v2
    assert json.loads(logs[-1].new_value)["version_id"] == v1


async def test_aba_never_revives_a_stale_draft(client, db_session, period):
    v1 = (await generate(client))["version_id"]
    await switch(client, v1, 0)
    stale = (await generate(client))["version_id"]
    v2 = (await generate(client))["version_id"]
    await switch(client, v2, 1)
    await switch(client, v1, 2, rollback=True)
    assert not (await detail(client, stale))["publishable"]
    await switch(client, stale, 3, expected=409)
    assert await audit_count(db_session) == 3


async def test_forged_success_cannot_bypass_revalidation(client, db_session, period):
    version = await db_session.get(ScheduleVersion, (await generate(client))["version_id"])
    snapshot = json.loads(version.data_snapshot)
    snapshot["exams"][0]["teachers"] = []
    record_review(snapshot, ValidationReport(), **snapshot["validation_context"])
    version.data_snapshot = json.dumps(snapshot)
    await db_session.commit()
    before = await current(db_session)
    assert "硬约束" in await switch(client, version.id, 0, expected=409)
    assert await current(db_session) == before
    assert not await audit_count(db_session)


async def test_changed_resources_block_application(client, db_session, period):
    v = (await generate(client))["version_id"]
    await db_session.execute(update(Classroom).values(capacity=10))
    await db_session.commit()
    stale = await detail(client, v)
    assert not stale["publishable"] and "变化" in stale["block_reason"]
    listed = (await client.get("/api/scheduler/versions")).json()["data"]["items"][0]
    assert listed["id"] == v and not listed["publishable"]
    assert listed["block_reason"] == stale["block_reason"]
    assert "变化" in await switch(client, v, 0, expected=409)
    assert not await db_session.scalar(select(Exam.id))
    assert not await audit_count(db_session)


async def test_list_rechecks_once_per_period_without_sharing_version_rules(
    client, period, monkeypatch
):
    from app.services import versioning

    first = (await generate(client))["version_id"]
    await switch(client, first, 0)
    cfg = await client.put("/api/scheduler/config", json={"fixed_teachers_per_room": 1})
    assert cfg.status_code == 200, cfg.text
    draft = (await generate(client))["version_id"]
    count = 0
    read = versioning.read_inputs

    async def counted(*args):
        nonlocal count
        count += 1
        return await read(*args)

    monkeypatch.setattr(versioning, "read_inputs", counted)
    resp = await client.get("/api/scheduler/versions")
    items = {item["id"]: item for item in resp.json()["data"]["items"]}
    assert count == 1
    assert items[first]["adjustable"] and items[draft]["publishable"]
    assert all("validation" not in item and "snapshot" not in item for item in items.values())


async def test_untracked_live_changes_not_overwritten(client, db_session, period):
    v = (await generate(client))["version_id"]
    await switch(client, v, 0)
    second = (await generate(client))["version_id"]
    await db_session.execute(update(Teacher).values(current_slots=9))
    await db_session.commit()
    before = await current(db_session)
    assert "不一致" in await switch(client, second, 1, expected=409)
    assert await current(db_session) == before
    assert await audit_count(db_session) == 1


async def test_interrupted_write_rolls_back_every_table(client, db_session, period, monkeypatch):
    v1 = (await generate(client))["version_id"]
    await switch(client, v1, 0)
    v2 = (await generate(client, fixed_teachers_per_room=1))["version_id"]
    before = await current(db_session)
    from app.services.current_schedule import replace_current

    async def interrupt(db, snapshot):
        await replace_current(db, snapshot)
        assert (await current(db)) != before
        raise HTTPException(409, "模拟中断")

    monkeypatch.setattr("app.services.versioning.replace_current", interrupt)
    assert "模拟中断" in await switch(client, v2, 1, expected=409)
    assert await current(db_session) == before
    assert (await db_session.get(ExamPeriod, period)).active_version_id == v1
    assert (await db_session.get(ScheduleVersion, v2)).status == Status.DRAFT
    assert await audit_count(db_session) == 1


async def test_new_calendar_preserves_history_and_can_switch_back(client, db_session, period):
    v1 = (await generate(client))["version_id"]
    await switch(client, v1, 0)
    before = await current(db_session)
    first = (await detail(client, v1))["snapshot"]
    second = await calendar(client, "2026-09-07")
    assert second != period
    v2 = (await generate(client, period_id=second))["version_id"]
    assert (await detail(client, v1))["snapshot"] == first
    assert await current(db_session) == before
    await switch(client, v2, 1)
    assert (await client.get("/api/time-slots/")).json()["data"]["period_id"] == second
    assert all(
        e["exam_date"].startswith("2026-09")
        for e in (await detail(client, v2))["snapshot"]["exams"]
    )
    await switch(client, v1, 2, rollback=True)
    assert (await client.get("/api/time-slots/")).json()["data"]["period_id"] == period
    assert await current(db_session) == before
    assert (await detail(client, v1))["snapshot"] == first


async def test_derived_preserves_locked_and_unselected_courses(client, db_session, period):
    preview = await generate(client, course_ids=[1])
    assert preview["kind"] == "partial" and not preview["publishable"]
    await switch(client, preview["version_id"], 0, expected=409)
    full = await generate(client)
    await switch(client, full["version_id"], 0)
    exams = (await detail(client, full["version_id"]))["snapshot"]["exams"]
    paper = next(e for e in exams if e["exam_label"] == "A")
    lock = await client.post(
        "/api/adjustments/set-lock",
        json={
            "exam_id": paper["exam_id"],
            "reason": "保留公共安排",
            "expected_revision": 1,
            "is_locked": True,
        },
    )
    assert lock.status_code == 200, lock.text
    locked = lock.json()["data"]["version_id"]
    activated = await detail(client, locked)
    assert activated["adjustable"] and activated["undoable"]
    initial = activated["snapshot"]
    assert initial["changes"][0]["before"]["is_locked"] is False
    assert initial["changes"][0]["after"]["is_locked"] is True
    derived = await generate(client, course_ids=[1, 2])
    assert (
        derived["kind"] == "derived" and derived["publishable"] and derived["exams_scheduled"] == 3
    )
    new = (await detail(client, derived["version_id"]))["snapshot"]

    def retained(s):
        return [e for e in s["exams"] if e["course_id"] in (1, 3)]

    assert retained(new) == retained(initial) and len(retained(new)) == 3
    assert new["validation_context"]["course_ids"] == [1, 2, 3]
    await switch(client, derived["version_id"], 2)
    assert (await db_session.get(Exam, paper["exam_id"])).is_locked


async def test_current_exports_follow_rollback_and_actual_workload(client, db_session, period):
    from io import BytesIO
    from openpyxl import load_workbook
    from app.services.export_service import export_teacher_stats_excel, export_json

    async def check(vid):
        sheet = load_workbook(
            BytesIO(await export_teacher_stats_excel(db_session, version_id=vid))
        ).active
        rows = list(sheet.values)
        assert rows[0][8] == "2026-06-01"
        loads = dict((await db_session.execute(select(Teacher.name, Teacher.current_slots))).all())
        assert {r[3]: r[7] for r in rows[2:]} == loads
        exported = await export_json(db_session, version_id=vid)
        assert all(e["time_slot"]["period_id"] == period for e in exported["exams"])
        assert all(e["time_slot"]["exam_date"] == "2026-06-01" for e in exported["exams"])
        return rows, exported["exams"]

    v1 = (await generate(client))["version_id"]
    await switch(client, v1, 0)
    first = await check(v1)
    v2 = (await generate(client, fixed_teachers_per_room=1))["version_id"]
    await switch(client, v2, 1)
    assert await check(v2) != first
    await switch(client, v1, 2, rollback=True)
    assert await check(v1) == first


async def test_stale_editor_cannot_target_reused_exam_id(client, db_session, period):
    v = (await generate(client))["version_id"]
    await switch(client, v, 0)
    second = (await generate(client))["version_id"]
    await switch(client, second, 1)
    before = await current(db_session)
    res = await client.post(
        "/api/adjustments/set-lock",
        json={"exam_id": 1, "expected_revision": 1, "reason": "旧页面", "is_locked": True},
    )
    assert res.status_code == 409
    assert await current(db_session) == before
    assert await audit_count(db_session) == 2
