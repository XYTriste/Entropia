"""两套路由共用版本化调剂，任何操作都必须指明当前修订号。"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StrictBool, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Exam, ExamTeacher, Teacher, TimeSlot
from app.models.exam import ExamStatus
from app.models.exam_teacher import ExamTeacherRole
from app.services import adjustment_service, teacher_transfer
from app.services.versioning import revise_current, undo_current

router = APIRouter()
Database = Annotated[AsyncSession, Depends(get_db)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Role = Literal["fixed", "patrol"]


class ChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=0)
    reason: Reason


class MoveExamTimeRequest(ChangeRequest):
    exam_id: PositiveInt
    new_time_slot_id: PositiveInt


class ChangeClassroomRequest(ChangeRequest):
    exam_id: PositiveInt
    old_classroom_id: PositiveInt
    new_classroom_id: PositiveInt


class LockRequest(ChangeRequest):
    exam_id: PositiveInt
    is_locked: StrictBool


class ChangeTeacherRequest(ChangeRequest):
    exam_id: PositiveInt
    old_teacher_id: PositiveInt
    new_teacher_id: PositiveInt
    role: Role = "fixed"


class RedoPatrolRequest(ChangeRequest):
    time_slot_id: PositiveInt


class TeacherSwapRequest(ChangeRequest):
    teacher_a_id: PositiveInt
    teacher_b_id: PositiveInt
    exam_a_id: PositiveInt
    exam_b_id: PositiveInt


class TeacherTransferRequest(ChangeRequest):
    from_teacher_id: PositiveInt
    to_teacher_id: PositiveInt
    exam_id: PositiveInt
    role: Role | None = None


class TeacherBatchTransferRequest(ChangeRequest):
    from_teacher_id: PositiveInt
    to_teacher_id: PositiveInt
    exam_ids: list[PositiveInt] | None = Field(None, min_length=1)


class UndoRequest(ChangeRequest):
    reason: Reason = "撤销最近调整"
    operation_id: PositiveInt | None = None


async def submit(db, request, kind, edit, **resources):
    """仅编辑候选快照，由版本服务统一加锁、校验、投影、记录操作及提交。"""
    args = request.model_dump(exclude={"expected_revision", "reason"})
    details = {"warnings": []}

    def mutate(snapshot):
        details.update(edit(snapshot, **args, **resources))

    version = await revise_current(
        db,
        expected_revision=request.expected_revision,
        kind=f"adjust:{kind}",
        reason=request.reason,
        mutate=mutate,
    )
    message = "调整已生效"
    return {
        "code": 0,
        "message": message,
        "data": {
            "success": True,
            "message": message,
            "operation_id": version["version_id"],
            **details,
            **version,
        },
    }


@router.post("/set-lock")
async def set_lock(req: LockRequest, db: Database):
    """锁定或解锁指定考试，保持其它明细不变。"""

    def change(snapshot, *, exam_id, is_locked):
        exam = teacher_transfer.find_exam(snapshot, exam_id)
        if exam.get("is_locked", False) == is_locked:
            raise HTTPException(409, "考试锁定状态未改变")
        exam["is_locked"] = is_locked
        return {"exam_id": exam_id, "is_locked": is_locked}

    return await submit(db, req, "lock", change)


@router.post("/move-exam-time")
async def move_exam_time_endpoint(req: MoveExamTimeRequest, db: Database):
    """移动考试并维护受影响的巡考名单。"""
    slot = await adjustment_service.dated_slot(db, req.new_time_slot_id)
    return await submit(
        db,
        req,
        "move_exam_time",
        adjustment_service.move_exam_time,
        slot=slot,
        pool=await teacher_transfer.teacher_pool(db),
    )


@router.post("/change-classroom")
async def change_classroom_endpoint(req: ChangeClassroomRequest, db: Database):
    """更换教室并同步原教室的固定监考。"""
    room = await adjustment_service.target_classroom(db, req.new_classroom_id)
    return await submit(db, req, "change_classroom", adjustment_service.change_classroom, room=room)


@router.post("/change-teacher")
async def change_teacher_endpoint(req: ChangeTeacherRequest, db: Database):
    """更换一项监考职责，巡考按整个半天交接。"""
    transfer = TeacherTransferRequest(
        **req.model_dump(exclude={"old_teacher_id", "new_teacher_id"}),
        from_teacher_id=req.old_teacher_id,
        to_teacher_id=req.new_teacher_id,
    )
    return await submit(
        db,
        transfer,
        "change_teacher",
        teacher_transfer.transfer_teacher,
        pool=await teacher_transfer.teacher_pool(db),
    )


@router.post("/redo-patrol")
async def redo_patrol_endpoint(req: RedoPatrolRequest, db: Database):
    """在场次与天数上限内重新选派本半天的巡考人员。"""
    return await submit(
        db,
        req,
        "redo_patrol",
        adjustment_service.redo_patrol,
        pool=await teacher_transfer.teacher_pool(db),
    )


@router.post("/teacher-swap")
async def teacher_swap_endpoint(req: TeacherSwapRequest, db: Database):
    """交换教师的固定或巡考职责。"""
    return await submit(
        db,
        req,
        "teacher_swap",
        teacher_transfer.swap_teachers,
        pool=await teacher_transfer.teacher_pool(db),
    )


@router.post("/teacher-transfer")
async def teacher_transfer_endpoint(req: TeacherTransferRequest, db: Database):
    """转交固定监考或同一半天的巡考职责。"""
    return await submit(
        db,
        req,
        "teacher_transfer",
        teacher_transfer.transfer_teacher,
        pool=await teacher_transfer.teacher_pool(db),
    )


@router.post("/teacher-batch-transfer")
async def teacher_batch_transfer_endpoint(req: TeacherBatchTransferRequest, db: Database):
    """按指定考试转交，省略考试列表时转交全部岗位。"""
    if req.exam_ids and len(set(req.exam_ids)) != len(req.exam_ids):
        raise HTTPException(422, "批量调剂考试编号不能重复")
    return await submit(
        db,
        req,
        "teacher_batch_transfer",
        teacher_transfer.batch_transfer,
        pool=await teacher_transfer.teacher_pool(db),
    )


@router.post("/undo-last")
async def undo_last_endpoint(req: UndoRequest, db: Database):
    """撤销当前版本对应的最近一次调整，不跨版本或考试批次。"""
    version = await undo_current(db, **req.model_dump())
    return {
        "code": 0,
        "message": "已撤销",
        "data": {"message": "已撤销", "success": True, **version},
    }


@router.get("/available-teachers")
async def get_available_teachers(
    db: Database,
    time_slot_id: int = Query(gt=0),
    exclude_teacher_id: int | None = Query(None, gt=0),
    role: Role = "fixed",
):
    """显示按实际日期和上下午核对的冲突，以及现行考表的去重负荷。"""
    slot = await adjustment_service.dated_slot(db, time_slot_id)
    codes = ("T1", "T2") if slot.slot_code in ("T1", "T2") else ("T3", "T4")
    assignments = await db.execute(
        select(ExamTeacher.teacher_id, ExamTeacher.role, Exam.time_slot_id)
        .join(Exam, Exam.id == ExamTeacher.exam_id)
        .join(TimeSlot, TimeSlot.id == Exam.time_slot_id)
        .where(
            Exam.status == ExamStatus.SCHEDULED,
            TimeSlot.exam_date == slot.exam_date,
            TimeSlot.period_id == slot.period_id,
            TimeSlot.slot_code.in_(codes),
        )
    )
    conflicts = {
        tid
        for tid, assigned_role, sid in assignments
        if role == "patrol" or assigned_role == ExamTeacherRole.PATROL or sid == time_slot_id
    }
    rows = await db.execute(
        select(
            Teacher.id, Teacher.name, Teacher.teacher_type, Teacher.current_slots, Teacher.max_slots
        )
        .where(Teacher.is_active)
        .order_by(Teacher.name)
    )
    teachers = [
        {
            "id": t.id,
            "name": t.name,
            "teacher_type": t.teacher_type.value,
            "current_slots": t.current_slots,
            "max_slots": t.max_slots,
            "has_conflict": t.id in conflicts,
        }
        for t in rows
        if t.id != exclude_teacher_id
    ]
    return {
        "code": 0,
        "message": "success",
        "data": {
            "teachers": teachers,
            "time_slot": {
                "id": time_slot_id,
                "day_name": "周" + "一二三四五六日"[slot.exam_date.weekday()],
                "slot_code": slot.slot_code,
                "time_range": f"{slot.start_time}-{slot.end_time}",
                "exam_date": slot.exam_date.isoformat(),
                "date_label": slot.exam_date.strftime("%m-%d"),
            },
        },
    }
