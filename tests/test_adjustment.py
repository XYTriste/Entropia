"""在发布后的版本上验证排考微调、调剂与精确撤销。"""

import json

import pytest
from sqlalchemy import select

from app.models import AuditLog, Classroom, Exam, ExamClassroom, ExamTeacher, PatrolTeacher
from app.models.exam_teacher import ExamTeacherRole
from app.utils.validators import (
    validate_hc03_max_two_classes_per_room,
    validate_hc04_room_capacity,
    validate_hc05_teacher_max_slots,
    validate_hc06_patrol_teacher_count,
)
from tests.adjustment_cases import (
    data,
    edit,
    loads,
    publish,
    rejected,
    slot,
    snapshot,
    substitute,
    team,
)


@pytest.fixture
async def plan(client, db_session, sample_time_slots):
    return await publish(client, db_session)


async def free_room(db, exam):
    used = {r["classroom_id"] for r in exam["classrooms"]}
    return await db.scalar(
        select(Classroom.id)
        .where(Classroom.id.not_in(used), Classroom.is_active, Classroom.capacity >= 25)
        .order_by(Classroom.id)
    )


async def confirm_undo(client, change, original):
    undone = await edit(client, "adjustments/undo-last", revision=change["revision"])
    assert undone["parent_version_id"] == change["version_id"]
    restored = await snapshot(client, undone["version_id"])
    assert restored["exams"] == original["exams"]
    assert restored["patrol_teachers"] == original["patrol_teachers"]
    return undone


class TestAdjustTimeSlot:
    async def test_move_keeps_coverage_and_undo_restores_loads(self, client, db_session, plan):
        exam, remaining = plan["exams"]
        initial = await loads(db_session)
        destination = await slot(db_session, "T3")
        change = await edit(
            client,
            "adjustments/move-exam-time",
            exam_id=exam["exam_id"],
            new_time_slot_id=destination,
        )
        moved = await snapshot(client, change["version_id"])
        first, second = moved["exams"]
        assert first["time_slot_id"] == destination and first["slot_code"] == "T3"
        assert second == remaining
        assert set(team(first, "patrol")).isdisjoint(team(second, "patrol"))
        actual = set(
            await db_session.execute(select(PatrolTeacher.time_slot_id, PatrolTeacher.teacher_id))
        )
        expected = {(e["time_slot_id"], t) for e in moved["exams"] for t in team(e, "patrol")}
        assert actual == expected
        assert sum((await loads(db_session)).values()) == sum(initial.values()) + 2
        await confirm_undo(client, change, plan)
        assert await loads(db_session) == initial

    async def test_room_occupied(self, client, db_session, plan):
        a, b = plan["exams"]
        assert a["classrooms"][0]["classroom_id"] == b["classrooms"][0]["classroom_id"]
        reason = await rejected(
            client,
            db_session,
            "adjustments/move-exam-time",
            exam_id=a["exam_id"],
            new_time_slot_id=b["time_slot_id"],
        )
        assert "HC-15" in reason

    async def test_teacher_occupied(self, client, db_session, sample_time_slots):
        parallel = await publish(client, db_session, parallel=True, limit=2)
        a, b = parallel["exams"]
        await edit(
            client,
            "adjustments/move-exam-time",
            exam_id=b["exam_id"],
            new_time_slot_id=await slot(db_session, "T3"),
        )
        await edit(
            client,
            "adjustments/change-teacher",
            revision=2,
            exam_id=b["exam_id"],
            old_teacher_id=team(b)[0],
            new_teacher_id=team(a)[0],
        )
        reason = await rejected(
            client,
            db_session,
            "adjustments/move-exam-time",
            revision=3,
            exam_id=b["exam_id"],
            new_time_slot_id=a["time_slot_id"],
        )
        assert "HC-17" in reason

    async def test_cannot_move_across_periods(self, client, db_session, plan):
        other = data(
            await client.post(
                "/api/time-slots/generate",
                json={"start_date": "2026-07-06", "weeks": 1, "new_period": True},
            )
        )
        reason = await rejected(
            client,
            db_session,
            "adjustments/move-exam-time",
            exam_id=plan["exams"][0]["exam_id"],
            new_time_slot_id=other["items"][0]["id"],
        )
        assert "批次" in reason

    async def test_invalid_slot(self, client, db_session, plan):
        await rejected(
            client,
            db_session,
            "adjustments/move-exam-time",
            status=404,
            exam_id=plan["exams"][0]["exam_id"],
            new_time_slot_id=99999,
        )

    @pytest.mark.parametrize("invalid", ["missing", "spaces", "revision"])
    async def test_requires_reason_and_revision(self, client, plan, invalid):
        exam = plan["exams"][0]
        body = {
            "exam_id": exam["exam_id"],
            "new_time_slot_id": 99999,
            "expected_revision": 1,
            "reason": "调班",
        }
        if invalid == "spaces":
            body["reason"] = "   "
        else:
            body.pop("reason" if invalid == "missing" else "expected_revision")
        resp = await client.post("/api/adjustments/move-exam-time", json=body)
        assert resp.status_code == 422
        assert resp.json()["detail"][0]["loc"][-1] == (
            "expected_revision" if invalid == "revision" else "reason"
        )

    async def test_audit_log(self, client, db_session, plan):
        change = await edit(
            client,
            "adjustments/move-exam-time",
            exam_id=plan["exams"][0]["exam_id"],
            new_time_slot_id=await slot(db_session, "T3"),
        )
        log = await db_session.scalar(
            select(AuditLog).where(AuditLog.action == "adjust:move_exam_time")
        )
        assert log.entity_type == "schedule_version"
        assert log.entity_id == change["version_id"]
        assert log.operator == "test-admin"
        assert log.reason == "紧急调班"
        assert log.created_at
        assert json.loads(log.old_value) == {
            "version_id": change["parent_version_id"],
            "revision": 1,
            "period_id": change["period_id"],
        }
        assert json.loads(log.new_value) == {
            "version_id": change["version_id"],
            "revision": 2,
            "period_id": change["period_id"],
        }


class TestAdjustClassroom:
    async def test_change_and_undo_restore_fixed_posts(self, client, db_session, plan):
        exam = plan["exams"][0]
        old = exam["classrooms"][0]["classroom_id"]
        new = await free_room(db_session, exam)
        change = await edit(
            client,
            "adjustments/change-classroom",
            exam_id=exam["exam_id"],
            old_classroom_id=old,
            new_classroom_id=new,
        )

        async def check_projection(expected):
            assert (
                await db_session.scalar(
                    select(ExamClassroom.classroom_id).where(
                        ExamClassroom.exam_id == exam["exam_id"]
                    )
                )
                == expected
            )
            fixed = await db_session.scalars(
                select(ExamTeacher.classroom_id).where(
                    ExamTeacher.exam_id == exam["exam_id"],
                    ExamTeacher.role == ExamTeacherRole.FIXED,
                )
            )
            assert fixed.all() == [expected, expected]

        await check_projection(new)
        await confirm_undo(client, change, plan)
        await check_projection(old)

    @pytest.mark.parametrize("capacity,error", [(10, "容量不足"), (80, "停用")])
    async def test_unavailable(self, client, db_session, plan, capacity, error):
        exam = plan["exams"][0]
        new = await db_session.scalar(select(Classroom.id).where(Classroom.capacity == capacity))
        reason = await rejected(
            client,
            db_session,
            "adjustments/change-classroom",
            exam_id=exam["exam_id"],
            old_classroom_id=exam["classrooms"][0]["classroom_id"],
            new_classroom_id=new,
        )
        assert error in reason

    async def test_occupied(self, client, db_session, sample_time_slots):
        a, b = (await publish(client, db_session, parallel=True))["exams"]
        reason = await rejected(
            client,
            db_session,
            "adjustments/change-classroom",
            exam_id=a["exam_id"],
            old_classroom_id=a["classrooms"][0]["classroom_id"],
            new_classroom_id=b["classrooms"][0]["classroom_id"],
        )
        assert "HC-15" in reason

    async def test_lock_rejects_move_and_change_room_until_unlocked(self, client, db_session, plan):
        exam = plan["exams"][0]
        eid = exam["exam_id"]
        await edit(client, "adjustments/set-lock", exam_id=eid, is_locked=True)
        assert await db_session.scalar(select(Exam.is_locked).where(Exam.id == eid)) is True
        args = dict(
            exam_id=eid,
            old_classroom_id=exam["classrooms"][0]["classroom_id"],
            new_classroom_id=await free_room(db_session, exam),
        )
        room = await rejected(
            client, db_session, "adjustments/change-classroom", revision=2, **args
        )
        moved = await rejected(
            client,
            db_session,
            "adjustments/move-exam-time",
            revision=2,
            exam_id=eid,
            new_time_slot_id=await slot(db_session, "T3"),
        )
        assert "锁定" in room and "锁定" in moved
        await edit(client, "adjustments/set-lock", revision=2, exam_id=eid, is_locked=False)
        assert await db_session.scalar(select(Exam.is_locked).where(Exam.id == eid)) is False
        await edit(client, "adjustments/change-classroom", revision=3, **args)


class TestAdjustTeacher:
    @pytest.mark.parametrize("path", ["teacher-transfer", "change-teacher"])
    async def test_exact_limit_and_undo_restore_counts(self, client, db_session, plan, path):
        exam = plan["exams"][0]
        source = team(exam)[0]
        target = await substitute(db_session, part_time=True)
        before = await loads(db_session)
        if path == "teacher-transfer":
            fields = dict(from_teacher_id=source, to_teacher_id=target)
        else:
            fields = dict(old_teacher_id=source, new_teacher_id=target)
        change = await edit(client, f"adjustments/{path}", exam_id=exam["exam_id"], **fields)
        assert "兼职" in change["warnings"][0]
        after = await loads(db_session)
        assert (after[source], after[target]) == (0, 1)
        assert team((await snapshot(client, change["version_id"]))["exams"][0]) == [
            target,
            team(exam)[1],
        ]
        await confirm_undo(client, change, plan)
        assert await loads(db_session) == before

    async def test_transfer_max_slots(self, client, db_session, plan):
        a, b = plan["exams"]
        reason = await rejected(
            client,
            db_session,
            "adjustments/teacher-transfer",
            exam_id=a["exam_id"],
            from_teacher_id=team(a)[0],
            to_teacher_id=team(b)[0],
        )
        assert "HC-05" in reason

    async def test_swap(self, client, db_session, plan):
        a, b = plan["exams"]
        change = await edit(
            client,
            "adjustments/teacher-swap",
            exam_a_id=a["exam_id"],
            exam_b_id=b["exam_id"],
            teacher_a_id=team(a)[0],
            teacher_b_id=team(b)[0],
        )
        assert change["swapped_exams"] == [a["exam_id"], b["exam_id"]]
        assert team((await snapshot(client, change["version_id"]))["exams"][1])[0] == team(a)[0]
        await confirm_undo(client, change, plan)

    async def test_swap_roles_applies_to_entire_half_day(self, client, db_session, plan):
        a, b = plan["exams"]
        source, target = team(a)[0], team(b, "patrol")[0]
        change = await edit(
            client,
            "adjustments/teacher-swap",
            exam_a_id=a["exam_id"],
            exam_b_id=b["exam_id"],
            teacher_a_id=source,
            teacher_b_id=target,
        )
        assert any("监考类型变更" in warning for warning in change["warnings"])
        changed = await snapshot(client, change["version_id"])
        assert target in team(changed["exams"][0])
        assert all(source in team(exam, "patrol") for exam in changed["exams"])
        assert all(source in patrol["teacher_ids"] for patrol in changed["patrol_teachers"])
        await confirm_undo(client, change, plan)


class TestBatchTransfer:
    async def test_batch_all_and_exact_undo(self, client, db_session, sample_time_slots):
        plan = await publish(client, db_session, limit=2)
        source = await substitute(db_session)
        for revision, exam in enumerate(plan["exams"], 1):
            previous = await edit(
                client,
                "transfer/transfer",
                revision=revision,
                exam_id=exam["exam_id"],
                from_teacher_id=team(exam)[0],
                to_teacher_id=source,
            )
        prior = await snapshot(client, previous["version_id"])
        target = await substitute(db_session)
        change = await edit(
            client,
            "adjustments/teacher-batch-transfer",
            revision=3,
            from_teacher_id=source,
            to_teacher_id=target,
        )
        assert change["transferred_count"] == 2
        assert set(change["exam_ids"]) == {e["exam_id"] for e in plan["exams"]}
        counts = await loads(db_session)
        assert (counts[source], counts[target]) == (0, 2)
        await confirm_undo(client, change, prior)
        counts = await loads(db_session)
        assert (counts[source], counts[target]) == (2, 0)

    async def test_insufficient_capacity(self, client, db_session, plan):
        a, b = plan["exams"]
        reason = await rejected(
            client,
            db_session,
            "adjustments/teacher-batch-transfer",
            from_teacher_id=team(a)[0],
            to_teacher_id=team(b)[0],
        )
        assert "HC-05" in reason

    async def test_no_assignments(self, client, db_session, plan):
        source = await substitute(db_session)
        detail = await rejected(
            client,
            db_session,
            "adjustments/teacher-batch-transfer",
            from_teacher_id=source,
            to_teacher_id=team(plan["exams"][0])[0],
        )
        assert "没有监考安排" in detail

    async def test_conflict(self, client, db_session, sample_time_slots):
        a, b = (await publish(client, db_session, parallel=True, limit=2))["exams"]
        reason = await rejected(
            client,
            db_session,
            "transfer/batch",
            from_teacher_id=team(a)[0],
            to_teacher_id=team(b)[0],
        )
        assert "HC-17" in reason

    async def test_reject_partial_set(self, client, db_session, plan):
        a, b = plan["exams"]
        target = await substitute(db_session)
        reason = await rejected(
            client,
            db_session,
            "transfer/batch",
            from_teacher_id=team(a)[0],
            to_teacher_id=target,
            exam_ids=[a["exam_id"], b["exam_id"]],
        )
        assert "全部指定考试" in reason
        reason = await rejected(
            client,
            db_session,
            "transfer/batch",
            from_teacher_id=team(a, "patrol")[0],
            to_teacher_id=target,
            exam_ids=[a["exam_id"]],
        )
        assert "巡考按半天" in reason


class TestReassignPatrol:
    async def test_no_substitutes_preserves_original_roster(
        self, client, db_session, sample_time_slots
    ):
        full = await publish(client, db_session, teacher_count=6)
        first = full["exams"][0]
        redo = await rejected(
            client, db_session, "adjustments/redo-patrol", time_slot_id=first["time_slot_id"]
        )
        assert "没有可替换的巡考教师" in redo
        moved = await rejected(
            client,
            db_session,
            "adjustments/move-exam-time",
            exam_id=first["exam_id"],
            new_time_slot_id=await slot(db_session, "T3"),
        )
        assert "仅有 0 名" in moved

    async def test_batch_patrol_counts_one_duty_per_half_day(self, client, db_session, plan):
        source = team(plan["exams"][0], "patrol")[0]
        target = await substitute(db_session)
        changed = await edit(client, "transfer/batch", from_teacher_id=source, to_teacher_id=target)
        assert changed["transferred_count"] == 1
        assert set(changed["exam_ids"]) == {e["exam_id"] for e in plan["exams"]}
        actual = set(await db_session.scalars(select(PatrolTeacher.teacher_id)))
        assert target in actual and source not in actual
        await confirm_undo(client, changed, plan)

    async def test_redo_patrol_and_undo(self, client, db_session, plan):
        first = plan["exams"][0]
        counts = await loads(db_session)
        change = await edit(client, "adjustments/redo-patrol", time_slot_id=first["time_slot_id"])
        updated = await snapshot(client, change["version_id"])
        replacements = change["patrol_teacher_ids"]
        assert len(set(replacements)) == 2
        assert set(replacements).isdisjoint(team(first, "patrol"))
        for exam in updated["exams"]:
            assert team(exam, "patrol") == replacements
        assert all(p["teacher_ids"] == replacements for p in updated["patrol_teachers"])
        assert set(await db_session.scalars(select(PatrolTeacher.teacher_id))) == set(replacements)
        await confirm_undo(client, change, plan)
        assert await loads(db_session) == counts

    async def test_invalid_slot(self, client, db_session, plan):
        await rejected(
            client, db_session, "adjustments/redo-patrol", status=404, time_slot_id=99999
        )

    async def test_transfer_patrol_acts_on_whole_duty(self, client, db_session, plan):
        a, b = plan["exams"]
        source = team(a, "patrol")[0]
        target = await substitute(db_session)
        change = await edit(
            client,
            "adjustments/change-teacher",
            exam_id=a["exam_id"],
            old_teacher_id=source,
            new_teacher_id=target,
            role="patrol",
        )
        assert set(change["exam_ids"]) == {a["exam_id"], b["exam_id"]}
        current = await loads(db_session)
        assert (current[source], current[target]) == (0, 1)
        actual = data(
            await client.get(
                "/api/adjustments/available-teachers", params={"time_slot_id": b["time_slot_id"]}
            )
        )
        selected = next(t for t in actual["teachers"] if t["id"] == target)
        assert selected["has_conflict"] is True and selected["current_slots"] == 1
        assert actual["time_slot"]["slot_code"] == b["slot_code"]

    async def test_locked_exam_prevents_patrol_change_from_other_slot(
        self, client, db_session, plan
    ):
        first, second = plan["exams"]
        await edit(client, "adjustments/set-lock", exam_id=first["exam_id"], is_locked=True)
        reason = await rejected(
            client,
            db_session,
            "adjustments/redo-patrol",
            revision=2,
            time_slot_id=second["time_slot_id"],
        )
        assert "锁定" in reason


class TestUndo:
    async def test_no_change_to_undo(self, client, db_session, plan):
        await rejected(client, db_session, "adjustments/undo-last")

    async def test_stale_or_wrong_operation_cannot_undo(self, client, db_session, plan):
        exam = plan["exams"][0]
        change = await edit(
            client,
            "adjustments/change-teacher",
            exam_id=exam["exam_id"],
            old_teacher_id=team(exam)[0],
            new_teacher_id=await substitute(db_session),
        )
        undo = f"transfer/undo/{change['operation_id']}"
        await rejected(client, db_session, undo, revision=1)
        await rejected(client, db_session, "transfer/undo/99999", revision=2)
        await rejected(
            client,
            db_session,
            "adjustments/redo-patrol",
            time_slot_id=exam["time_slot_id"],
            revision=1,
        )
        result = data(await client.post(f"/api/{undo}?expected_revision=2"))
        assert result["revision"] == 3
        assert (await snapshot(client, result["version_id"]))["exams"] == plan["exams"]
        await rejected(client, db_session, undo, revision=3)
        history = data(
            await client.get("/api/transfer/history", params={"period_id": result["period_id"]})
        )
        assert history["items"][0]["operation_id"] == change["operation_id"]


class TestHardConstraints:
    def test_hc03_max_two_classes_per_room(self):
        assert validate_hc03_max_two_classes_per_room(2)[0] is True
        assert validate_hc03_max_two_classes_per_room(3)[0] is False

    def test_hc04_classroom_capacity(self):
        assert validate_hc04_room_capacity(50, 50)[0] is True
        assert validate_hc04_room_capacity(50, 51)[0] is False

    def test_hc05_teacher_max_slots(self):
        assert validate_hc05_teacher_max_slots(4, 4)[0] is True
        assert validate_hc05_teacher_max_slots(4, 5)[0] is False

    def test_hc06_legacy_patrol_validator(self):
        """现有独立校验器固定要求 3 名，排考引擎另有可配置规则。"""
        assert validate_hc06_patrol_teacher_count(3)[0] is True
        assert validate_hc06_patrol_teacher_count(2)[0] is False
        assert validate_hc06_patrol_teacher_count(4)[0] is False
