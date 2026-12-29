"""对完整版本快照执行调时、换室和巡考重排，未通过校验的候选数据不写库。"""

from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import select

from app.models import Classroom, TimeSlot
from app.services.teacher_transfer import find_exam, period, sync_patrol


async def dated_slot(db, slot_id):
    row = (
        await db.execute(
            select(
                TimeSlot.id,
                TimeSlot.exam_date,
                TimeSlot.slot_code,
                TimeSlot.period_id,
                TimeSlot.start_time,
                TimeSlot.end_time,
            ).where(TimeSlot.id == slot_id, TimeSlot.exam_date.is_not(None))
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(404, "考试时段不存在或尚无具体日期")
    return row


async def target_classroom(db, classroom_id):
    room = (
        await db.execute(
            select(Classroom.id, Classroom.capacity, Classroom.is_active).where(
                Classroom.id == classroom_id
            )
        )
    ).one_or_none()
    if room is None:
        raise HTTPException(404, "目标教室不存在")
    if not room.is_active:
        raise HTTPException(409, "目标教室已停用")
    return room


def change_classroom(snapshot, *, exam_id, old_classroom_id, new_classroom_id, room):
    exam = find_exam(snapshot, exam_id)
    allocation = next(
        (r for r in exam["classrooms"] if r["classroom_id"] == old_classroom_id), None
    )
    if allocation is None:
        raise HTTPException(404, "未找到原考场")
    if any(r["classroom_id"] == new_classroom_id for r in exam["classrooms"]):
        raise HTTPException(409, "目标教室已分配给本场考试")
    if allocation["student_count"] > room.capacity:
        raise HTTPException(409, "目标教室容量不足")
    allocation["classroom_id"] = new_classroom_id
    for teacher in exam["teachers"]:
        if teacher["role"] == "fixed" and teacher["classroom_id"] == old_classroom_id:
            teacher["classroom_id"] = new_classroom_id
    return {"exam_id": exam_id}


def _assign_period(snapshot, target, pool, *, moved=None):
    """重建目标半天的巡考。在其他半天保持原岗，计场时重复的巡考明细只算一次。"""
    context = snapshot["validation_context"]
    count = context["patrol_teacher_count"]
    max_days = context["max_days"]
    duties = defaultdict(set)
    blocked = set()
    affected = []
    for exam in snapshot["exams"]:
        half = period(exam)
        if half == target:
            affected.append(exam)
        for row in exam["teachers"]:
            tid = row["teacher_id"]
            if row["role"] == "fixed":
                duties[tid].add((exam["exam_date"], exam["slot_code"]))
                if half == target:
                    blocked.add(tid)
            elif half != target:
                duties[tid].add(half)
    if not affected:
        raise HTTPException(409, "该半天没有考试")

    # 移动考试优先沿用目的地已有的巡考人员，主动重排则优先选替补。
    reference = next((e for e in affected if e is not moved), affected[0])
    posts = [t for t in reference["teachers"] if t["role"] == "patrol"]
    old = [t["teacher_id"] for t in posts]
    if len(old) != count or len(set(old)) != count:
        raise HTTPException(409, "巡考原始名单与配置不一致，无法重新分配")
    choices = []
    for tid, teacher in pool.items():
        if tid in blocked or len(duties[tid]) >= teacher.max_slots:
            continue
        if max_days is not None and len({day for day, _ in duties[tid]} | {target[0]}) > max_days:
            continue
        substitute = (tid in old) if moved is None else (tid not in old)
        choices.append((substitute, len(duties[tid]), tid))
    if len(choices) < count:
        raise HTTPException(409, f"该半天需要 {count} 名巡考，仅有 {len(choices)} 名符合条件")
    selected = [tid for _, _, tid in sorted(choices)[:count]]
    if moved is None and set(selected) == set(old):
        raise HTTPException(409, "没有可替换的巡考教师")
    # 保持未换人的巡考分组。新教师只接替空出来的岗位。
    replacements = iter(tid for tid in selected if tid not in old)
    team = [
        dict(
            post,
            teacher_id=post["teacher_id"] if post["teacher_id"] in selected else next(replacements),
        )
        for post in posts
    ]
    for exam in affected:
        fixed = [t for t in exam["teachers"] if t["role"] == "fixed"]
        exam["teachers"] = fixed + [t.copy() for t in team]
    sync_patrol(snapshot)
    return [t["teacher_id"] for t in team]


def move_exam_time(snapshot, *, exam_id, new_time_slot_id, slot, pool):
    exam = find_exam(snapshot, exam_id)
    if slot.period_id != snapshot["period_id"]:
        raise HTTPException(409, "不能把考试移动到其他考试批次")
    if exam["time_slot_id"] == new_time_slot_id:
        raise HTTPException(409, "新旧考试时段相同")
    exam.update(
        time_slot_id=new_time_slot_id,
        exam_date=slot.exam_date.isoformat(),
        slot_code=slot.slot_code,
    )
    team = _assign_period(snapshot, period(exam), pool, moved=exam)
    return {"exam_id": exam_id, "patrol_teacher_ids": team}


def redo_patrol(snapshot, *, time_slot_id, pool):
    exam = next((e for e in snapshot["exams"] if e["time_slot_id"] == time_slot_id), None)
    if exam is None:
        raise HTTPException(404, "该时段没有考试")
    team = _assign_period(snapshot, period(exam), pool)
    return {"time_slot_id": time_slot_id, "patrol_teacher_ids": team}
