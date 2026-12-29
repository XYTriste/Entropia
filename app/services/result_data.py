"""现行考表和历史快照的公共只读模型，供列表、矩阵、统计和导出使用。"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date as calendar_date
from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import raiseload, selectinload

from app.database import get_db
from app.models import (
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    ExamTeacher,
    PatrolTeacher,
    ScheduleVersion,
    Teacher,
    TimeSlot,
)
from app.models.exam import ExamStatus
from app.services.current_schedule import duty_key
from app.services.data_guard import lock_schedule_inputs
from app.services.exam_periods import resolve_period
from app.services.publication_guard import read_snapshot

DAY_NAMES = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五"}


def record_list(record, key):
    rows = record.get(key, [])
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise HTTPException(409, "版本明细不完整，请核对原始快照。")
    return rows


@dataclass
class ResultSource:
    period_id: int | None
    version_id: int | None
    snapshot: dict = field(default_factory=dict)
    inputs: dict = field(default_factory=dict)
    version_status: str | None = None


async def result_source(
    db: Annotated[AsyncSession, Depends(get_db)],
    version_id: Annotated[
        int | None, Query(description="指定版本时读取其快照，否则查询现行考表")
    ] = None,
    period_id: Annotated[int | None, Query(description="限制到指定考试批次")] = None,
) -> ResultSource:
    """显式查询历史时禁止回落到现行表，避免主键复用后展示错误日期或资源。"""
    if version_id is None:
        # 一次结果读取会分批查询考试、教室和教师，不能在中间切换现行版本。
        await lock_schedule_inputs(db)
    if period_id is not None:
        await resolve_period(db, period_id)
    if version_id is None:
        return ResultSource(period_id, None)
    version = (
        await db.get(ScheduleVersion, version_id, populate_existing=True)
        if 0 < version_id <= 2147483647
        else None
    )
    if not version:
        raise HTTPException(404, f"版本(id={version_id})不存在")
    if period_id is not None and version.period_id != period_id:
        raise HTTPException(409, "该版本不属于指定考试批次。")
    snapshot = read_snapshot(version.data_snapshot)
    if not snapshot or not isinstance(snapshot.get("exams"), list):
        raise HTTPException(409, "版本缺少可读的考试快照。")
    return ResultSource(
        version.period_id,
        version.id,
        snapshot,
        read_snapshot(version.inputs_snapshot) or {},
        version.status.value,
    )


def _slot_info(row: dict, period_id: int | None) -> dict:
    day = row.get("day_of_week")
    if row.get("slot_code") not in (None, "", "T1", "T2", "T3", "T4"):
        raise HTTPException(409, "考试节次无效。")
    exam_date = row.get("exam_date")
    label = None
    if exam_date:
        try:
            actual = calendar_date.fromisoformat(exam_date)
        except (TypeError, ValueError) as exc:
            raise HTTPException(409, "版本中的考试日期无效。") from exc
        label = actual.strftime("%m-%d")
        day = actual.isoweekday()
    start, end = row.get("start_time"), row.get("end_time")
    return {
        "id": row.get("time_slot_id"),
        "period_id": period_id,
        "day_of_week": day,
        "day_name": DAY_NAMES.get(day, ""),
        "slot_code": row.get("slot_code"),
        "time_range": f"{start}-{end}" if start and end else "",
        "start_time": start,
        "end_time": end,
        "exam_date": exam_date,
        "date_label": label,
    }


def _format_exam(row: dict, period_id: int | None) -> dict:
    """仅返回展示所需字段，不透传版本的私有输入和校验上下文。"""
    slot = _slot_info(row, period_id)
    rooms = []
    for room in record_list(row, "classrooms"):
        rid = room.get("classroom_id")
        rooms.append(
            {
                "classroom_id": rid,
                "classroom_name": room.get("classroom_name") or f"教室{rid}",
                "capacity": room.get("capacity", 0),
                "total_students": room.get("student_count", 0),
                "classes": [
                    {
                        "class_id": a.get("class_id"),
                        "class_name": a.get("class_name") or f"班级{a.get('class_id')}",
                        "student_count": a.get("student_count", 0),
                    }
                    for a in record_list(room, "class_assignments")
                ],
            }
        )
    room_names = {r["classroom_id"]: r["classroom_name"] for r in rooms}
    teachers = [
        {
            "teacher_id": t.get("teacher_id"),
            "teacher_name": t.get("teacher_name") or f"教师{t.get('teacher_id')}",
            "teacher_type": t.get("teacher_type"),
            "max_slots": t.get("max_slots"),
            "role": t.get("role", "fixed"),
            "classroom_id": t.get("classroom_id"),
            "classroom_name": room_names.get(t.get("classroom_id")),
            "patrol_group_name": t.get("patrol_group_name"),
        }
        for t in record_list(row, "teachers")
    ]
    eid = row.get("exam_id", row.get("id"))
    return {
        **slot,
        "id": eid,
        "exam_id": eid,
        "course_id": row.get("course_id"),
        "course_name": row.get("course_name") or f"课程{row.get('course_id')}",
        "course_type": row.get("course_type", "major"),
        "exam_label": row.get("exam_label"),
        "is_locked": row.get("is_locked", False),
        "status": row.get("status", "scheduled"),
        "time_slot_id": slot["id"],
        "time_slot": slot,
        "classrooms": rooms,
        "teachers": teachers,
        "fixed_teachers": [t for t in teachers if t["role"] == "fixed"],
        "patrol_teachers": [t for t in teachers if t["role"] == "patrol"],
        "total_students": sum(r["total_students"] for r in rooms),
    }


def _current_row(exam: Exam) -> dict:
    ts = exam.time_slot
    row = {
        "exam_id": exam.id,
        "course_id": exam.course_id,
        "course_name": exam.course.name,
        "course_type": exam.course.course_type.value,
        "exam_label": exam.exam_label.value if exam.exam_label else None,
        "status": exam.status.value,
        "is_locked": exam.is_locked,
        "time_slot_id": exam.time_slot_id,
        "exam_date": ts.exam_date.isoformat() if ts and ts.exam_date else None,
        "day_of_week": ts.day_of_week if ts else None,
        "slot_code": ts.slot_code if ts else None,
        "start_time": ts.start_time if ts else None,
        "end_time": ts.end_time if ts else None,
        "classrooms": [
            {
                "classroom_id": r.classroom_id,
                "classroom_name": r.classroom.name,
                "capacity": r.classroom.capacity,
                "student_count": r.total_students,
                "class_assignments": [
                    {
                        "class_id": a.class_id,
                        "class_name": a.class_.name,
                        "student_count": a.student_count,
                    }
                    for a in r.class_assignments
                ],
            }
            for r in exam.classroom_assignments
        ],
        "teachers": [
            {
                "teacher_id": t.teacher_id,
                "teacher_name": t.teacher.name,
                "teacher_type": t.teacher.teacher_type.value,
                "max_slots": t.teacher.max_slots,
                "role": t.role.value,
                "classroom_id": t.classroom_id,
                "patrol_group_name": t.patrol_group_name,
            }
            for t in exam.teacher_assignments
        ],
    }
    return {
        **_format_exam(row, ts.period_id if ts else None),
        "created_at": exam.created_at,
        "updated_at": exam.updated_at,
    }


def frozen_classes(source: ResultSource) -> dict[int, dict]:
    """仅读取已冻结的班级名称和年级，保留输入中未排到的班级。"""
    groups = {}
    for course in record_list(source.inputs, "courses"):
        for link in record_list(course, "class_links"):
            group = link.get("class_")
            if isinstance(group, dict) and group.get("id") is not None:
                groups[group["id"]] = {"name": group.get("name"), "grade": group.get("grade")}
    return groups


def _historical_rows(source: ResultSource, *, require_names=False) -> list[dict]:
    """历史明细缺少时间或巡考信息时，只能从同一版本的输入和巡考表补充。"""
    slots = {s["id"]: s for s in record_list(source.inputs, "slots")}
    teachers = {t["id"]: t for t in record_list(source.inputs, "teachers")}
    rooms = {r["id"]: r for r in record_list(source.inputs, "classrooms")}
    courses = {c["id"]: c for c in record_list(source.inputs, "courses")}
    groups = frozen_classes(source)
    patrols = defaultdict(dict)
    for group in record_list(source.snapshot, "patrol_teachers"):
        names = group.get("teacher_names", [])
        for i, tid in enumerate(group.get("teacher_ids", [])):
            t = teachers.get(tid, {})
            patrols[group["time_slot_id"]][tid] = {
                "role": "patrol",
                "teacher_id": tid,
                "teacher_name": names[i] if i < len(names) else t.get("name"),
                "teacher_type": t.get("teacher_type"),
                "max_slots": t.get("max_slots"),
            }
    rows = []
    for original in record_list(source.snapshot, "exams"):
        sid = original.get("time_slot_id")
        row = original.copy()
        if sid in slots:
            for key in ("exam_date", "day_of_week", "slot_code", "start_time", "end_time"):
                if row.get(key) is None:
                    row[key] = slots[sid].get(key)
        course = courses.get(row.get("course_id"), {})
        row["course_name"] = row.get("course_name") or course.get("name")
        row["course_type"] = row.get("course_type") or course.get("course_type", "major")
        row["classrooms"] = []
        for raw in record_list(original, "classrooms"):
            room = raw.copy()
            frozen = rooms.get(raw.get("classroom_id"), {})
            room["classroom_name"] = room.get("classroom_name") or frozen.get("name")
            if room.get("capacity") is None:
                room["capacity"] = frozen.get("capacity", 0)
            room["class_assignments"] = []
            for assignment in record_list(raw, "class_assignments"):
                group = groups.get(assignment.get("class_id"), {})
                name = assignment.get("class_name") or group.get("name")
                room["class_assignments"].append({**assignment, "class_name": name})
            if room.get("student_count") is None:
                room["student_count"] = sum(a["student_count"] for a in room["class_assignments"])
            row["classrooms"].append(room)
        posts = []
        for post in record_list(row, "teachers"):
            tid = post.get("teacher_id")
            t = teachers.get(tid, {})
            patrol = patrols[sid].get(tid, {}) if post.get("role") == "patrol" else {}
            posts.append(
                {
                    "teacher_type": t.get("teacher_type"),
                    "max_slots": t.get("max_slots"),
                    **post,
                    "teacher_name": post.get("teacher_name")
                    or patrol.get("teacher_name")
                    or t.get("name"),
                }
            )
        listed = {t.get("teacher_id") for t in posts if t.get("role") == "patrol"}
        row["teachers"] = posts + [t for tid, t in patrols[sid].items() if tid not in listed]
        # 旧记录在查询页面允许用编号代称。可下发的报表则必须找到真实名称。
        if require_names and (
            not row["course_name"]
            or any(not room["classroom_name"] for room in row["classrooms"])
            or any(
                not g["class_name"] for room in row["classrooms"] for g in room["class_assignments"]
            )
            or any(not t.get("teacher_name") for t in row["teachers"])
        ):
            raise HTTPException(409, "版本缺少课程、考场、班级或教师名称，无法可靠导出。")
        item = _format_exam(row, source.period_id)
        if not isinstance(item["is_locked"], bool) or not isinstance(item["course_name"], str):
            raise HTTPException(409, "版本中的考试信息无效。")
        for room in item["classrooms"]:
            if not isinstance(room["classroom_name"], str) or type(room["capacity"]) is not int:
                raise HTTPException(409, "版本中的考场信息无效。")
        rows.append(item)
    return rows


async def read_exams(
    db: AsyncSession,
    source: ResultSource,
    *,
    status: ExamStatus | None = ExamStatus.SCHEDULED,
    exam_id: int | None = None,
    course_id: int | None = None,
    time_slot_id: int | None = None,
    require_names: bool = False,
) -> list[dict]:
    if source.version_id is not None:
        try:
            rows = _historical_rows(source, require_names=require_names)
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            raise HTTPException(409, "版本中的考试明细无效。") from exc
        return [
            row
            for row in rows
            if (status is None or row["status"] == status.value)
            and (exam_id is None or row["id"] == exam_id)
            and (course_id is None or row["course_id"] == course_id)
            and (time_slot_id is None or row["time_slot_id"] == time_slot_id)
        ]

    rooms = selectinload(Exam.classroom_assignments)
    query = (
        select(Exam)
        .options(
            raiseload("*"),
            selectinload(Exam.course),
            selectinload(Exam.time_slot),
            rooms.selectinload(ExamClassroom.classroom),
            rooms.selectinload(ExamClassroom.class_assignments).selectinload(
                ExamClassroomClass.class_
            ),
            selectinload(Exam.teacher_assignments).selectinload(ExamTeacher.teacher),
        )
        .execution_options(populate_existing=True)
    )
    if source.period_id is not None:
        query = query.where(
            Exam.time_slot_id.in_(select(TimeSlot.id).where(TimeSlot.period_id == source.period_id))
        )
    if status is not None:
        query = query.where(Exam.status == status)
    if exam_id is not None:
        query = query.where(Exam.id == exam_id)
    if course_id is not None:
        query = query.where(Exam.course_id == course_id)
    if time_slot_id is not None:
        query = query.where(Exam.time_slot_id == time_slot_id)
    rows = [_current_row(exam) for exam in await db.scalars(query.order_by(Exam.id))]
    # 旧投影可能只在时段巡考表中记人。只补当前查询结果实际占用的节次。
    if rows:
        patrols = defaultdict(list)
        for sid, tid, name, kind, limit in await db.execute(
            select(
                PatrolTeacher.time_slot_id,
                Teacher.id,
                Teacher.name,
                Teacher.teacher_type,
                Teacher.max_slots,
            )
            .join(Teacher, Teacher.id == PatrolTeacher.teacher_id)
            .where(PatrolTeacher.time_slot_id.in_({e["time_slot_id"] for e in rows}))
            .order_by(PatrolTeacher.teacher_id)
        ):
            patrols[sid].append(
                {
                    "teacher_id": tid,
                    "teacher_name": name,
                    "teacher_type": kind.value,
                    "max_slots": limit,
                    "role": "patrol",
                    "classroom_id": None,
                    "classroom_name": None,
                    "patrol_group_name": None,
                }
            )
        for row in rows:
            listed = {t["teacher_id"] for t in row["patrol_teachers"]}
            for post in patrols[row["time_slot_id"]]:
                if post["teacher_id"] not in listed:
                    row["teachers"].append(post)
                    row["patrol_teachers"].append(post)
    return rows


def day_key(exam):
    return exam["exam_date"] or exam["day_name"]


def exam_order(exam):
    return (exam["exam_date"] or str(exam["day_of_week"]), exam["slot_code"] or "")


def distinct_duties(exams):
    """固定按节计，巡考按同一实际日期的半天计。旧单周数据使用星期。"""
    seen = set()
    for e in sorted(exams, key=exam_order):
        day, code = day_key(e), e["slot_code"]
        if not day or not code:
            continue
        for t in e["teachers"]:
            slot_id = e["time_slot_id"] or (day, code)
            key = t["teacher_id"], duty_key(t["role"], slot_id, day, code)
            if key not in seen:
                seen.add(key)
                yield e, t
