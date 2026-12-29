"""隔离外层临时暂停策略，继续测试调整、调剂、撤销及审计业务。"""

import json

import pytest
from sqlalchemy import select

from app.models import Exam, ExamClassroom, ExamTeacher, PatrolTeacher
from app.models.exam import ExamStatus
from app.models.exam_teacher import ExamTeacherRole
from app.utils.validators import (
    validate_hc03_max_two_classes_per_room,
    validate_hc04_room_capacity,
    validate_hc05_teacher_max_slots,
    validate_hc06_patrol_teacher_count,
)


pytestmark = pytest.mark.usefixtures("legacy_adjustment_routes")


@pytest.fixture
async def other_exam(
    db_session, sample_courses, sample_time_slots, sample_classrooms, sample_teachers
):
    """创建独立于 sample_exam 的考试，可指定与其共用的时段、教室或教师。"""

    async def create(slot=1, room=1, teacher=2, role=ExamTeacherRole.FIXED):
        assigned = sample_teachers[teacher]
        classroom_id = sample_classrooms[room].id
        exam = Exam(
            course_id=sample_courses[3].id,
            time_slot_id=sample_time_slots[slot].id,
            status=ExamStatus.SCHEDULED,
            classroom_assignments=[
                ExamClassroom(classroom_id=classroom_id, total_students=40)
            ],
            teacher_assignments=[
                ExamTeacher(
                    teacher_id=assigned.id,
                    role=role,
                    classroom_id=(
                        classroom_id if role == ExamTeacherRole.FIXED else None
                    ),
                )
            ],
        )
        db_session.add(exam)
        assigned.current_slots += 1
        await db_session.flush()
        return exam

    return create


async def post(client, action, **fields):
    return await client.post(
        f"/api/adjustments/{action}", json={"reason": "监考安排变更", **fields}
    )


def success(response):
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["code"] == 0
    assert result["data"]["success"] is True
    return result["data"]


def rejected(response, expected):
    assert response.status_code == 400, response.text
    errors = response.json()["detail"]["errors"]
    assert any(expected in error for error in errors), errors


async def teachers(db_session, exam_id):
    return set(
        await db_session.scalars(
            select(ExamTeacher.teacher_id).where(ExamTeacher.exam_id == exam_id)
        )
    )


class TestAdjustTimeSlot:
    async def test_move_and_undo(
        self, client, db_session, sample_exam, sample_time_slots
    ):
        initial = sample_exam.time_slot_id
        target = sample_time_slots[1].id
        data = success(
            await post(
                client,
                "move-exam-time",
                exam_id=sample_exam.id,
                new_time_slot_id=target,
            )
        )
        assert data["exam_id"] == sample_exam.id
        await db_session.refresh(sample_exam)
        assert sample_exam.time_slot_id == target
        undo = success(await client.post("/api/adjustments/undo-last"))
        assert undo["undone_action"] == "move_exam_time"
        await db_session.refresh(sample_exam)
        assert sample_exam.time_slot_id == initial

    async def test_room_occupied(self, client, sample_exam, other_exam):
        occupied = await other_exam(room=0)
        resp = await post(
            client,
            "move-exam-time",
            exam_id=sample_exam.id,
            new_time_slot_id=occupied.time_slot_id,
        )
        rejected(resp, "教室冲突")

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="调整时段未校验固定监考教师在新时段的冲突",
    )
    async def test_teacher_occupied(self, client, sample_exam, other_exam):
        occupied = await other_exam(teacher=0)
        resp = await post(
            client,
            "move-exam-time",
            exam_id=sample_exam.id,
            new_time_slot_id=occupied.time_slot_id,
        )
        if resp.status_code == 200:
            success(resp)
            pytest.fail("同一教师被允许在同一时段监考两场不同的考试")
        rejected(resp, "教师")

    async def test_invalid_slot(self, client, sample_exam):
        resp = await post(
            client, "move-exam-time", exam_id=sample_exam.id, new_time_slot_id=99999
        )
        rejected(resp, "不存在")

    async def test_missing_reason(self, client, sample_exam, sample_time_slots):
        resp = await client.post(
            "/api/adjustments/move-exam-time",
            json={
                "exam_id": sample_exam.id,
                "new_time_slot_id": sample_time_slots[1].id,
            },
        )
        assert resp.status_code == 422
        assert resp.json()["detail"][0]["loc"] == ["body", "reason"]

    async def test_locked_exam(
        self, client, db_session, sample_exam, sample_time_slots
    ):
        sample_exam.is_locked = True
        await db_session.commit()
        exam_id, initial = sample_exam.id, sample_exam.time_slot_id
        resp = await post(
            client,
            "move-exam-time",
            exam_id=exam_id,
            new_time_slot_id=sample_time_slots[1].id,
        )
        rejected(resp, "锁定")
        assert (
            await db_session.scalar(select(Exam.time_slot_id).where(Exam.id == exam_id))
            == initial
        )

    async def test_audit_log(self, client, sample_exam, sample_time_slots):
        initial, target = sample_exam.time_slot_id, sample_time_slots[1].id
        success(
            await post(
                client,
                "move-exam-time",
                exam_id=sample_exam.id,
                new_time_slot_id=target,
            )
        )
        response = await client.get("/api/audit-logs/")
        assert response.status_code == 200
        entries = response.json()["data"]["items"]
        assert {item["action"] for item in entries} == {"move_exam_time", "api_write"}
        (log,) = [item for item in entries if item["action"] == "move_exam_time"]
        assert log["action"] == "move_exam_time"
        assert log["entity_type"] == "exam"
        assert log["entity_id"] == sample_exam.id
        assert log["operator"] == "test-admin"
        assert log["reason"] == "监考安排变更"
        assert log["created_at"]
        assert json.loads(log["old_value"])["time_slot_id"] == initial
        assert json.loads(log["new_value"])["time_slot_id"] == target


class TestAdjustClassroom:
    @pytest.fixture
    def change_room(self, client, sample_exam, sample_classrooms):
        async def change():
            return await post(
                client,
                "change-classroom",
                exam_id=sample_exam.id,
                old_classroom_id=sample_classrooms[0].id,
                new_classroom_id=sample_classrooms[1].id,
            )

        return change

    async def test_change_room(
        self, change_room, db_session, sample_exam, sample_classrooms
    ):
        data = success(await change_room())
        assert data["exam_id"] == sample_exam.id
        await db_session.refresh(sample_exam)
        target = sample_classrooms[1].id
        assert [room.classroom_id for room in sample_exam.classroom_assignments] == [
            target
        ]
        assert [
            teacher.classroom_id for teacher in sample_exam.teacher_assignments
        ] == [target, target]

    async def test_capacity_insufficient(
        self, change_room, db_session, sample_classrooms
    ):
        sample_classrooms[1].capacity = 49
        await db_session.flush()
        rejected(await change_room(), "容量不足")

    async def test_inactive(self, change_room, db_session, sample_classrooms):
        sample_classrooms[1].is_active = False
        await db_session.flush()
        rejected(await change_room(), "停用")

    async def test_occupied(self, change_room, other_exam):
        await other_exam(slot=0)
        rejected(await change_room(), "教室冲突")

    @pytest.mark.xfail(
        strict=True, raises=pytest.fail.Exception, reason="更换教室未检查考试锁定状态"
    )
    async def test_locked_exam(self, change_room, db_session, sample_exam):
        sample_exam.is_locked = True
        await db_session.flush()
        resp = await change_room()
        if resp.status_code == 200:
            success(resp)
            pytest.fail("锁定场次仍可更换教室")
        rejected(resp, "锁定")

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="撤销换教室后，固定监考教师仍指向新教室",
    )
    async def test_undo_restores_teacher_rooms(
        self, change_room, client, db_session, sample_exam, sample_classrooms
    ):
        success(await change_room())
        data = success(await client.post("/api/adjustments/undo-last"))
        assert data["undone_action"] == "change_classroom"
        await db_session.refresh(sample_exam)
        original = sample_classrooms[0].id
        assert sample_exam.classroom_assignments[0].classroom_id == original
        rooms = [teacher.classroom_id for teacher in sample_exam.teacher_assignments]
        if rooms == [sample_classrooms[1].id] * 2:
            pytest.fail("两名固定监考仍在撤销前的教室")
        assert rooms == [original, original]


class TestAdjustTeacher:
    @pytest.mark.parametrize(
        "other,role,warning",
        [
            (2, ExamTeacherRole.FIXED, None),
            (35, ExamTeacherRole.FIXED, "策略平衡"),
            (2, ExamTeacherRole.PATROL, "监考类型变更"),
        ],
    )
    async def test_swap(
        self,
        client,
        db_session,
        sample_exam,
        sample_teachers,
        other_exam,
        other,
        role,
        warning,
    ):
        second = await other_exam(teacher=other, role=role)
        first_teacher, second_teacher = sample_teachers[0], sample_teachers[other]
        data = success(
            await post(
                client,
                "teacher-swap",
                teacher_a_id=first_teacher.id,
                teacher_b_id=second_teacher.id,
                exam_a_id=sample_exam.id,
                exam_b_id=second.id,
            )
        )
        assert data["swapped_exams"] == [sample_exam.id, second.id]
        assert await teachers(db_session, sample_exam.id) == {
            second_teacher.id,
            sample_teachers[1].id,
        }
        assert await teachers(db_session, second.id) == {first_teacher.id}
        assert first_teacher.current_slots == second_teacher.current_slots == 1
        if warning:
            assert any(warning in message for message in data["warnings"])
        else:
            assert data["warnings"] == []

    @pytest.mark.parametrize("action", ["teacher-transfer", "change-teacher"])
    async def test_replace(
        self, action, client, db_session, sample_exam, sample_teachers
    ):
        source, target = sample_teachers[0], sample_teachers[35]
        if action == "teacher-transfer":
            fields = {"from_teacher_id": source.id, "to_teacher_id": target.id}
        else:
            fields = {"old_teacher_id": source.id, "new_teacher_id": target.id}
        data = success(await post(client, action, exam_id=sample_exam.id, **fields))
        assert any("兼职" in message for message in data["warnings"])
        assert await teachers(db_session, sample_exam.id) == {
            target.id,
            sample_teachers[1].id,
        }
        assert (source.current_slots, target.current_slots) == (0, 1)

    async def test_transfer_max_slots(
        self, client, db_session, sample_teachers, sample_exam
    ):
        target = sample_teachers[2]
        target.current_slots = target.max_slots
        await db_session.flush()
        resp = await post(
            client,
            "teacher-transfer",
            exam_id=sample_exam.id,
            from_teacher_id=sample_teachers[0].id,
            to_teacher_id=target.id,
        )
        assert resp.status_code == 400
        assert "场次超限" in resp.json()["detail"]

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="单场转移重复计入新增的一场，错误拒绝刚好满额的教师",
    )
    async def test_transfer_exactly_at_limit(
        self, client, db_session, sample_teachers, sample_exam
    ):
        target = sample_teachers[2]
        target.current_slots = target.max_slots - 1
        await db_session.flush()
        limit = target.max_slots
        resp = await post(
            client,
            "teacher-transfer",
            exam_id=sample_exam.id,
            from_teacher_id=sample_teachers[0].id,
            to_teacher_id=target.id,
        )
        if (
            resp.status_code == 400
            and f"场次超限: {limit+1}/{limit}" in resp.json()["detail"]
        ):
            pytest.fail("转移一场却累加了两场")
        success(resp)
        assert target.current_slots == limit

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="撤销更换监考教师未恢复双方场次计数",
    )
    async def test_undo_change_teacher(
        self, client, db_session, sample_teachers, sample_exam
    ):
        source, target = sample_teachers[0], sample_teachers[2]
        success(
            await post(
                client,
                "change-teacher",
                exam_id=sample_exam.id,
                old_teacher_id=source.id,
                new_teacher_id=target.id,
            )
        )
        undo = success(await client.post("/api/adjustments/undo-last"))
        assert undo["undone_action"] == "change_teacher"
        assert await teachers(db_session, sample_exam.id) == {
            source.id,
            sample_teachers[1].id,
        }
        counts = source.current_slots, target.current_slots
        if counts == (0, 1):
            pytest.fail("撤销后两名教师仍保留更换后的监考场次")
        assert counts == (1, 0)


class TestBatchTransfer:
    async def test_transfer_and_undo(
        self, client, db_session, sample_teachers, sample_exam, other_exam
    ):
        second = await other_exam(teacher=0)
        source, target = sample_teachers[0], sample_teachers[2]
        data = success(
            await post(
                client,
                "teacher-batch-transfer",
                from_teacher_id=source.id,
                to_teacher_id=target.id,
            )
        )
        assert data["transferred_count"] == 2
        assert set(data["exam_ids"]) == {sample_exam.id, second.id}
        assert await teachers(db_session, sample_exam.id) == {
            target.id,
            sample_teachers[1].id,
        }
        assert await teachers(db_session, second.id) == {target.id}
        assert (source.current_slots, target.current_slots) == (0, 2)
        undo = success(await client.post("/api/adjustments/undo-last"))
        assert undo["undone_type"] == "batch_transfer"
        assert await teachers(db_session, sample_exam.id) == {
            source.id,
            sample_teachers[1].id,
        }
        assert await teachers(db_session, second.id) == {source.id}
        assert (source.current_slots, target.current_slots) == (2, 0)

    async def test_insufficient_capacity(
        self, client, db_session, sample_teachers, sample_exam, other_exam
    ):
        await other_exam(teacher=0)
        target = sample_teachers[2]
        target.max_slots = 1
        await db_session.flush()
        resp = await post(
            client,
            "teacher-batch-transfer",
            from_teacher_id=sample_teachers[0].id,
            to_teacher_id=target.id,
        )
        assert resp.status_code == 400
        assert "容量不足" in resp.json()["detail"]

    async def test_empty(self, client, sample_teachers):
        resp = await post(
            client,
            "teacher-batch-transfer",
            from_teacher_id=sample_teachers[0].id,
            to_teacher_id=sample_teachers[2].id,
        )
        assert resp.status_code == 400
        assert "没有监考安排" in resp.json()["detail"]

    async def test_conflict(
        self, client, db_session, sample_teachers, sample_exam, other_exam
    ):
        await other_exam(slot=0)
        await db_session.commit()
        exam_id = sample_exam.id
        expected = {sample_teachers[0].id, sample_teachers[1].id}
        resp = await post(
            client,
            "teacher-batch-transfer",
            from_teacher_id=sample_teachers[0].id,
            to_teacher_id=sample_teachers[2].id,
        )
        assert resp.status_code == 400
        assert "时段冲突" in resp.json()["detail"]
        assert await teachers(db_session, exam_id) == expected

    async def test_undo_nothing(self, client):
        resp = await client.post("/api/adjustments/undo-last")
        assert resp.status_code == 400
        assert "没有可撤销" in resp.json()["detail"]


async def redo_patrol(client, slot_id):
    try:
        return await post(client, "redo-patrol", time_slot_id=slot_id)
    except NameError as error:
        if error.name == "PatrolTeacher":
            pytest.fail("重排巡场未导入 PatrolTeacher")
        raise


@pytest.mark.xfail(
    strict=True,
    raises=pytest.fail.Exception,
    reason="redo_patrol_teachers 引用了未导入的 PatrolTeacher",
)
class TestReassignPatrol:
    async def test_clear_patrol_assignments(
        self, client, db_session, sample_exam, sample_teachers
    ):
        """当前接口清除旧巡场记录，实际重排由排考引擎执行。"""
        slot_id, teacher_id = sample_exam.time_slot_id, sample_teachers[2].id
        db_session.add_all(
            [
                PatrolTeacher(time_slot_id=slot_id, teacher_id=teacher_id),
                ExamTeacher(
                    exam_id=sample_exam.id,
                    teacher_id=teacher_id,
                    role=ExamTeacherRole.PATROL,
                ),
            ]
        )
        await db_session.flush()
        result = success(await redo_patrol(client, slot_id))
        assert result["time_slot_id"] == slot_id
        assert await teachers(db_session, sample_exam.id) == {
            teacher.id for teacher in sample_teachers[:2]
        }
        assert (
            await db_session.scalar(
                select(PatrolTeacher).where(PatrolTeacher.time_slot_id == slot_id)
            )
            is None
        )

    async def test_invalid_slot(self, client):
        resp = await redo_patrol(client, 99999)
        assert resp.status_code == 404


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
