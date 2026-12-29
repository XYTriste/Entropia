"""从版本明细重建现行表，并按业务键双向对账。调用方持有排考写锁。"""

from collections import Counter, defaultdict

from fastapi import HTTPException
from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Exam, ExamClassroom, ExamClassroomClass, ExamTeacher, PatrolTeacher, Teacher
from app.models.exam import ExamStatus, ExamLabel
from app.models.exam_teacher import ExamTeacherRole


def duty_key(role, slot_id, exam_date, slot_code):
    """固定岗逐节计，巡考按实际日期、半天计。"""
    if role == "fixed":
        return ("fixed", slot_id)
    return ("patrol", exam_date, 1 if slot_code in ("T1", "T2") else 2)


def _records(snapshot: dict):
    """按版本内的考试编号关联。子表自增主键不参与历史版本对比。"""
    exams, rooms, groups, posts, patrol = [], [], [], [], []
    duties = defaultdict(set)
    for e in snapshot.get("exams", []):
        eid, sid = e["exam_id"], e["time_slot_id"]
        exams.append(
            (eid, e["course_id"], sid, e["exam_label"], ExamStatus.SCHEDULED, e["is_locked"])
        )
        for r in e["classrooms"]:
            rid = r["classroom_id"]
            rooms.append((eid, rid, r["student_count"]))
            groups.extend(
                (eid, rid, a["class_id"], a["student_count"]) for a in r["class_assignments"]
            )
        for t in e["teachers"]:
            tid = t["teacher_id"]
            posts.append((eid, tid, t["role"], t["classroom_id"], t["patrol_group_name"]))
            duties[tid].add(duty_key(t["role"], sid, e["exam_date"], e["slot_code"]))
    for entry in snapshot.get("patrol_teachers", []):
        patrol.extend((entry["time_slot_id"], tid) for tid in entry["teacher_ids"])
    return exams, rooms, groups, posts, patrol, [(tid, len(work)) for tid, work in duties.items()]


async def check_current(db: AsyncSession, snapshot: dict):
    r, g, t, p = ExamClassroom, ExamClassroomClass, ExamTeacher, PatrolTeacher
    queries = [
        select(
            Exam.id, Exam.course_id, Exam.time_slot_id, Exam.exam_label, Exam.status, Exam.is_locked
        ),
        select(r.exam_id, r.classroom_id, r.total_students),
        select(r.exam_id, r.classroom_id, g.class_id, g.student_count)
        .select_from(g)
        .outerjoin(r, r.id == g.exam_classroom_id),
        select(t.exam_id, t.teacher_id, t.role, t.classroom_id, t.patrol_group_name),
        select(p.time_slot_id, p.teacher_id),
        select(Teacher.id, Teacher.current_slots).where(Teacher.current_slots != 0),
    ]
    expected = _records(snapshot)
    for query, rows in zip(queries, expected, strict=True):
        actual = await db.execute(query)
        if Counter(tuple(row) for row in actual) != Counter(rows):
            raise HTTPException(
                409, "现行考表、巡考或教师工作量与版本记录不一致，请先核对，禁止覆盖"
            )


async def replace_current(db: AsyncSession, snapshot: dict):
    exams, rooms, groups, posts, patrol, loads = _records(snapshot)
    # 仅替换已经逐项核对的现行投影，版本快照和历史审计永久保留。
    for model in (ExamClassroomClass, ExamTeacher, ExamClassroom, PatrolTeacher, Exam):
        await db.execute(delete(model))
    await db.execute(
        insert(Exam.__table__),
        [
            dict(
                id=eid,
                course_id=cid,
                time_slot_id=sid,
                exam_label=ExamLabel(label) if label else None,
                status=status,
                is_locked=locked,
            )
            for eid, cid, sid, label, status, locked in exams
        ],
    )
    await db.execute(
        insert(ExamClassroom.__table__),
        [dict(exam_id=eid, classroom_id=rid, total_students=count) for eid, rid, count in rooms],
    )
    room_ids = {
        (eid, rid): key
        for key, eid, rid in await db.execute(
            select(ExamClassroom.id, ExamClassroom.exam_id, ExamClassroom.classroom_id)
        )
    }
    await db.execute(
        insert(ExamClassroomClass.__table__),
        [
            dict(exam_classroom_id=room_ids[eid, rid], class_id=cid, student_count=count)
            for eid, rid, cid, count in groups
        ],
    )
    await db.execute(
        insert(ExamTeacher.__table__),
        [
            dict(
                exam_id=eid,
                teacher_id=tid,
                role=ExamTeacherRole(role),
                classroom_id=rid,
                patrol_group_name=group,
            )
            for eid, tid, role, rid, group in posts
        ],
    )
    await db.execute(
        insert(PatrolTeacher.__table__),
        [dict(time_slot_id=sid, teacher_id=tid) for sid, tid in patrol],
    )
    # 按不同场次数合并 UPDATE，归零未参与新版本的教师，避免重复发布累加。
    buckets = defaultdict(list)
    for tid, count in loads:
        buckets[count].append(tid)
    await db.execute(update(Teacher).where(Teacher.current_slots != 0).values(current_slots=0))
    for count, ids in buckets.items():
        await db.execute(update(Teacher).where(Teacher.id.in_(ids)).values(current_slots=count))
    await check_current(db, snapshot)
