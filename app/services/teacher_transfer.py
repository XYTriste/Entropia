"""教师调剂只编辑候选快照，写入、校验和撤销由版本服务统一处理。"""

from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Teacher


async def teacher_pool(db: AsyncSession) -> dict:
    """读基础配置，工作量从本次候选考表计算。"""
    rows = await db.execute(
        select(Teacher.id, Teacher.teacher_type, Teacher.max_slots).where(
            Teacher.is_active, Teacher.max_slots > 0
        )
    )
    return {row.id: row for row in rows}


def find_exam(snapshot, exam_id):
    for exam in snapshot["exams"]:
        if exam["exam_id"] == exam_id:
            return exam
    raise HTTPException(404, f"当前考表中没有考试 {exam_id}")


def period(exam):
    return exam["exam_date"], 1 if exam["slot_code"] in ("T1", "T2") else 2


def sync_patrol(snapshot):
    """每个时段只保留一条巡考记录，防止调剂后时段表与考试明细分离。"""
    assignments = {}
    for exam in snapshot["exams"]:
        sid = exam["time_slot_id"]
        team = [t["teacher_id"] for t in exam["teachers"] if t["role"] == "patrol"]
        if sid in assignments and set(assignments[sid]) != set(team):
            raise HTTPException(409, "同一时段的巡考名单不一致")
        assignments[sid] = team
    snapshot["patrol_teachers"] = [
        {"time_slot_id": sid, "teacher_ids": team} for sid, team in assignments.items()
    ]


def _assignment(exam, teacher_id, role=None):
    for row in exam["teachers"]:
        if row["teacher_id"] == teacher_id and (role is None or row["role"] == role):
            return row
    raise HTTPException(404, f"考试 {exam['exam_id']} 没有指定教师的监考安排")


def _posting(snapshot, exam, teacher_id, role=None):
    """固定岗只对应一间考场，巡考岗对应同半天所有正在考试的场次。"""
    row = _assignment(exam, teacher_id, role)
    if row["role"] == "fixed":
        return [(exam["exam_id"], row)]
    return [
        (e["exam_id"], _assignment(e, teacher_id, "patrol"))
        for e in snapshot["exams"]
        if period(e) == period(exam)
    ]


def _check_pair(pool, source, target):
    if source == target:
        raise HTTPException(409, "调剂双方不能是同一名教师")
    if source not in pool or target not in pool:
        raise HTTPException(409, "教师不存在、已停用或不参与监考")
    if pool[source].teacher_type != pool[target].teacher_type:
        return ["涉及专任和兼职教师，请确认监考策略平衡"]
    return []


def swap_teachers(snapshot, *, teacher_a_id, teacher_b_id, exam_a_id, exam_b_id, pool):
    warnings = _check_pair(pool, teacher_a_id, teacher_b_id)
    left = _posting(snapshot, find_exam(snapshot, exam_a_id), teacher_a_id)
    right = _posting(snapshot, find_exam(snapshot, exam_b_id), teacher_b_id)
    a, b = left[0][1], right[0][1]
    if a["role"] != b["role"]:
        warnings.append("监考类型变更，固定监考与巡考互换")
    elif left[0][0] == right[0][0] and a["classroom_id"] == b["classroom_id"]:
        raise HTTPException(409, "双方在同一岗位，无需交换")
    for _, row in left:
        row["teacher_id"] = teacher_b_id
    for _, row in right:
        row["teacher_id"] = teacher_a_id
    if "patrol" in (a["role"], b["role"]):
        sync_patrol(snapshot)
    return {"swapped_exams": [exam_a_id, exam_b_id], "warnings": warnings}


def transfer_teacher(snapshot, *, from_teacher_id, to_teacher_id, exam_id, role, pool):
    warnings = _check_pair(pool, from_teacher_id, to_teacher_id)
    exam = find_exam(snapshot, exam_id)
    changes = _posting(snapshot, exam, from_teacher_id, role)
    for _, row in changes:
        row["teacher_id"] = to_teacher_id
    if changes[0][1]["role"] == "patrol":
        sync_patrol(snapshot)
    return {"exam_id": exam_id, "exam_ids": [eid for eid, _ in changes], "warnings": warnings}


def batch_transfer(snapshot, *, from_teacher_id, to_teacher_id, exam_ids, pool):
    """指定范围必须全部命中，选中巡考时必须覆盖该半天，避免静默扩大范围。"""
    warnings = _check_pair(pool, from_teacher_id, to_teacher_id)
    selected = set(exam_ids) if exam_ids is not None else None
    changes = {}
    patrols = defaultdict(set)
    for exam in snapshot["exams"]:
        eid = exam["exam_id"]
        for row in exam["teachers"]:
            if row["teacher_id"] != from_teacher_id:
                continue
            if row["role"] == "patrol":
                patrols[period(exam)].add(eid)
            if selected is None or eid in selected:
                changes[eid] = row
    if selected is not None and selected != changes.keys():
        raise HTTPException(409, "转出教师未参加全部指定考试，未转交任何场次")
    if not changes:
        raise HTTPException(409, "转出教师没有监考安排")
    patrol_count = 0
    for group in patrols.values():
        if group.intersection(changes):
            if not group.issubset(changes):
                raise HTTPException(409, "巡考按半天调剂，请选择该半天的全部考试")
            patrol_count += 1
    for row in changes.values():
        row["teacher_id"] = to_teacher_id
    if patrol_count:
        sync_patrol(snapshot)
    fixed_count = sum(row["role"] == "fixed" for row in changes.values())
    return {
        "transferred_count": fixed_count + patrol_count,
        "exam_ids": sorted(changes),
        "warnings": warnings,
    }
