"""查询现行投影或指定版本。所有视图使用同一套考试、考场和监考口径。"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date as calendar_date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import raiseload, selectinload

from app.database import get_db
from app.models import (
    Class,
    Course,
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    ExamTeacher,
    ScheduleVersion,
    Teacher,
    TimeSlot,
)
from app.models.exam import ExamStatus
from app.services.data_guard import lock_schedule_inputs
from app.services.exam_periods import resolve_period
from app.services.publication_guard import read_snapshot

router = APIRouter()
DAY_NAMES = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五"}


def _response(**data):
    return {"code": 0, "message": "success", "data": data}


def _rows(record, key):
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


async def result_source(
    db: AsyncSession = Depends(get_db),
    version_id: int | None = Query(None, description="指定版本时读取其快照，否则查询现行考表"),
    period_id: int | None = Query(None, description="限制到指定考试批次"),
) -> ResultSource:
    """显式查询历史时禁止回落到现行表，避免主键复用后展示错误日期或资源。"""
    if version_id is None:
        # 一次结果读取会分批查询考试、教室和教师，不能在中间切换现行版本。
        await lock_schedule_inputs(db)
    if period_id is not None:
        await resolve_period(db, period_id)
    if version_id is None:
        return ResultSource(period_id, None)
    version = await db.get(ScheduleVersion, version_id) if 0 < version_id <= 2147483647 else None
    if not version:
        raise HTTPException(404, f"版本(id={version_id})不存在")
    if period_id is not None and version.period_id != period_id:
        raise HTTPException(409, "该版本不属于指定考试批次。")
    snapshot = read_snapshot(version.data_snapshot)
    if not snapshot or not isinstance(snapshot.get("exams"), list):
        raise HTTPException(409, "版本缺少可读的考试快照。")
    return ResultSource(
        version.period_id, version.id, snapshot, read_snapshot(version.inputs_snapshot) or {}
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
        "exam_date": exam_date,
        "date_label": label,
    }


def _format_exam(row: dict, period_id: int | None) -> dict:
    """仅返回展示所需字段，不透传版本的私有输入和校验上下文。"""
    slot = _slot_info(row, period_id)
    rooms = []
    for room in _rows(row, "classrooms"):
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
                    for a in _rows(room, "class_assignments")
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
        for t in _rows(row, "teachers")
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


def _historical_rows(source: ResultSource) -> list[dict]:
    """历史明细缺少时间或巡考信息时，只能从同一版本的输入和巡考表补充。"""
    slots = {s["id"]: s for s in _rows(source.inputs, "slots")}
    teachers = {t["id"]: t for t in _rows(source.inputs, "teachers")}
    patrols = defaultdict(dict)
    for group in _rows(source.snapshot, "patrol_teachers"):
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
    for original in _rows(source.snapshot, "exams"):
        sid = original.get("time_slot_id")
        row = original.copy()
        if sid in slots:
            for key in ("exam_date", "day_of_week", "slot_code", "start_time", "end_time"):
                if row.get(key) is None:
                    row[key] = slots[sid].get(key)
        posts = _rows(row, "teachers")
        listed = {t.get("teacher_id") for t in posts if t.get("role") == "patrol"}
        row["teachers"] = posts + [t for tid, t in patrols[sid].items() if tid not in listed]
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
) -> list[dict]:
    if source.version_id is not None:
        try:
            rows = _historical_rows(source)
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
    return [_current_row(exam) for exam in await db.scalars(query.order_by(Exam.id))]


def _date_key(exam):
    return exam["exam_date"] or exam["day_name"]


def _order(exam):
    return (exam["exam_date"] or str(exam["day_of_week"]), exam["slot_code"] or "")


def _event(exam):
    return {
        key: exam[key]
        for key in (
            "exam_id",
            "course_id",
            "course_name",
            "course_type",
            "exam_label",
            "is_locked",
            "time_slot_id",
            "day_of_week",
            "day_name",
            "slot_code",
            "time_range",
            "exam_date",
            "date_label",
        )
    }


def _matches(exam, search):
    names = [exam["course_name"]]
    names.extend(t["teacher_name"] for t in exam["teachers"])
    for room in exam["classrooms"]:
        names.append(room["classroom_name"])
        names.extend(c["class_name"] for c in room["classes"])
    return any(search in name.casefold() for name in names if isinstance(name, str))


@router.get("/", response_model=dict)
async def list_exams(
    db: AsyncSession = Depends(get_db),
    source: ResultSource = Depends(result_source),
    time_slot_id: int | None = None,
    course_id: int | None = None,
    status: ExamStatus | None = None,
    course_type: str | None = None,
    date: str | None = Query(None, description="实际考试日期或星期，例如 2026-06-01 或周一"),
    search: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
) -> dict:
    """考试列表。快照与现行表共用日期、课程、状态和关键词过滤。"""
    exams = await read_exams(
        db,
        source,
        status=status or ExamStatus.SCHEDULED,
        time_slot_id=time_slot_id,
        course_id=course_id,
    )
    if date:
        exams = [e for e in exams if date in (e["exam_date"], e["day_name"])]
    if course_type:
        wanted = {"public", "common"} if course_type in ("common", "public") else {course_type}
        exams = [e for e in exams if e["course_type"] in wanted]
    if search:
        exams = [e for e in exams if _matches(e, search.casefold())]
    return _response(total=len(exams), items=exams[skip : skip + limit], skip=skip, limit=limit)


@router.get("/{exam_id}", response_model=dict)
async def get_exam(
    exam_id: int, db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    exams = await read_exams(db, source, exam_id=exam_id, status=None)
    if not exams:
        raise HTTPException(404, f"考试(id={exam_id})不存在")
    return _response(**exams[0])


def _day_matrix():
    return {code: [] for code in ("T1", "T2", "T3", "T4")}


@router.get("/overview/matrix", response_model=dict)
async def get_exam_overview_matrix(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    matrix = defaultdict(_day_matrix)
    for exam in await read_exams(db, source):
        if _date_key(exam) and exam["slot_code"]:
            matrix[_date_key(exam)][exam["slot_code"]].append(
                {
                    **_event(exam),
                    "classrooms": exam["classrooms"],
                    "teachers": exam["teachers"],
                    "total_students": exam["total_students"],
                }
            )
    return _response(matrix=matrix)


def _fixed_names(exam, room):
    return [
        t["teacher_name"]
        for t in exam["fixed_teachers"]
        if t["classroom_id"] == room["classroom_id"]
    ]


@router.get("/classrooms/matrix", response_model=dict)
async def get_classroom_matrix(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    matrix = defaultdict(lambda: defaultdict(list))
    for e in await read_exams(db, source):
        if not _date_key(e) or not e["slot_code"]:
            continue
        for r in e["classrooms"]:
            matrix[r["classroom_name"]][f"{_date_key(e)}-{e['slot_code']}"].append(
                {
                    **_event(e),
                    "total_students": r["total_students"],
                    "class_names": [c["class_name"] for c in r["classes"]],
                    "teacher_names": _fixed_names(e, r),
                }
            )
    return _response(matrix=matrix)


@router.get("/patrol/matrix", response_model=dict)
async def get_patrol_matrix(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    """巡考矩阵按实际节次展示，空白节次不补造记录。"""
    matrix = defaultdict(_day_matrix)
    groups, seen = set(), set()
    for e in await read_exams(db, source):
        day, code = _date_key(e), e["slot_code"]
        if not day or not code:
            continue
        for t in e["patrol_teachers"]:
            key = day, code, t["teacher_id"]
            if key in seen:
                continue
            seen.add(key)
            matrix[day][code].append(
                {
                    **t,
                    "day_name": e["day_name"],
                    "day_of_week": e["day_of_week"],
                    "exam_date": e["exam_date"],
                    "date_label": e["date_label"],
                }
            )
            if t["patrol_group_name"]:
                groups.add(t["patrol_group_name"])
    palette = ["#E0F2FE", "#FEF3C7", "#D1FAE5", "#FCE7F3", "#EDE9FE", "#FFEDD5", "#E5E7EB"]
    return _response(
        matrix=matrix,
        group_colors={g: palette[i % len(palette)] for i, g in enumerate(sorted(groups))},
    )


def distinct_duties(exams):
    """固定按节计，巡考按同一实际日期的半天计。旧单周数据使用星期。"""
    seen = set()
    for e in sorted(exams, key=_order):
        day, code = _date_key(e), e["slot_code"]
        if not day or not code:
            continue
        for t in e["teachers"]:
            shift = code if t["role"] == "fixed" else ("上午" if code in ("T1", "T2") else "下午")
            key = t["teacher_id"], t["role"], day, shift
            if key not in seen:
                seen.add(key)
                yield e, t


async def _teacher_events(db, source):
    exams = await read_exams(db, source)
    if source.version_id is not None:
        staff = _rows(source.inputs, "teachers")
    else:
        staff = (
            (
                await db.execute(
                    select(Teacher.id, Teacher.name, Teacher.teacher_type, Teacher.max_slots)
                    .where(Teacher.is_active)
                    .order_by(Teacher.id)
                )
            )
            .mappings()
            .all()
        )
    teachers = {
        t["id"]: {
            "teacher_id": t["id"],
            "teacher_name": t.get("name"),
            "teacher_type": t.get("teacher_type"),
            "max_slots": t.get("max_slots"),
            "events": [],
        }
        for t in staff
        if t.get("id") is not None
    }
    for exam, teacher in distinct_duties(exams):
        tid = teacher["teacher_id"]
        if tid not in teachers:
            teachers[tid] = {
                k: teacher[k] for k in ("teacher_id", "teacher_name", "teacher_type", "max_slots")
            }
            teachers[tid]["events"] = []
        rooms = [
            room
            for room in exam["classrooms"]
            if teacher["role"] == "patrol" or room["classroom_id"] == teacher["classroom_id"]
        ]
        classes = dict.fromkeys(c["class_name"] for r in rooms for c in r["classes"])
        teachers[tid]["events"].append(
            {
                **_event(exam),
                "role": teacher["role"],
                "patrol_group_name": teacher["patrol_group_name"],
                "classrooms": [r["classroom_name"] for r in rooms],
                "assigned_classroom": teacher["classroom_name"],
                "class_names": list(classes)[:4],
                "student_count": sum(r["total_students"] for r in rooms),
                "room_details": [
                    {
                        "classroom": r["classroom_name"],
                        "student_count": r["total_students"],
                        "class_names": [c["class_name"] for c in r["classes"]][:4],
                    }
                    for r in rooms
                ],
            }
        )
    return sorted(teachers.values(), key=lambda t: -len(t["events"]))


@router.get("/teachers/gantt", response_model=dict)
async def get_teacher_gantt(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    return _response(teachers=await _teacher_events(db, source))


@router.get("/teachers/day-distribution", response_model=dict)
async def get_teacher_day_distribution(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    teachers = []
    for t in await _teacher_events(db, source):
        days = {}
        fixed = 0
        for event in t["events"]:
            fixed += event["role"] == "fixed"
            day = _date_key(event)
            days.setdefault(
                day, {"date": day, "day_name": event["day_name"], "slot_code": event["slot_code"]}
            )
        total = len(t["events"])
        teachers.append(
            {
                "teacher_id": t["teacher_id"],
                "teacher_name": t["teacher_name"],
                "total_events": total,
                "fixed_count": fixed,
                "patrol_count": total - fixed,
                "unique_days_count": len(days),
                "day_list": list(days.values()),
            }
        )
    teachers.sort(key=lambda t: (-t["total_events"], -t["unique_days_count"]))
    return _response(teachers=teachers)


async def _class_schedules(db, source, class_id=None):
    """一次读取所有相关考试，历史名单仅来自该版本的班级资料和考场分配。"""
    classes = {}
    if source.version_id is None:
        query = select(Class.id, Class.name, Class.grade)
        if class_id is not None:
            query = query.where(Class.id == class_id)
        for cid, name, grade in await db.execute(query):
            classes[cid] = {"class_id": cid, "class_name": name, "grade": grade, "exams": []}
    else:
        for course in _rows(source.inputs, "courses"):
            for link in _rows(course, "class_links"):
                group = link.get("class_")
                if isinstance(group, dict) and group.get("id") is not None:
                    cid = group["id"]
                    classes[cid] = {
                        "class_id": cid,
                        "class_name": group.get("name"),
                        "grade": group.get("grade"),
                        "exams": [],
                    }
    for e in sorted(await read_exams(db, source), key=_order):
        assigned = defaultdict(list)
        for room in e["classrooms"]:
            for group in room["classes"]:
                cid = group["class_id"]
                if class_id is not None and cid != class_id:
                    continue
                classes.setdefault(
                    cid,
                    {
                        "class_id": cid,
                        "class_name": group["class_name"],
                        "grade": None,
                        "exams": [],
                    },
                )
                assigned[cid].append(room)
        for cid, rooms in assigned.items():
            classes[cid]["exams"].append(
                {
                    **_event(e),
                    "status": e["status"],
                    "classroom_name": "、".join(r["classroom_name"] for r in rooms),
                    "teacher_names": [name for r in rooms for name in _fixed_names(e, r)],
                }
            )
    for group in classes.values():
        group["exam_count"] = len(group["exams"])
    return classes


@router.get("/classes/{class_id}/schedule", response_model=dict)
async def get_class_schedule(
    class_id: int, db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    classes = await _class_schedules(db, source, class_id)
    if class_id not in classes:
        raise HTTPException(404, f"班级(id={class_id})不存在")
    return _response(**classes[class_id])


@router.get("/classes/batch-schedule", response_model=dict)
async def get_batch_class_schedule(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    classes = await _class_schedules(db, source)
    return _response(
        classes=sorted(classes.values(), key=lambda g: (-(g["grade"] or 0), g["class_name"]))
    )


def _ab_analysis(exams):
    papers = {e["exam_label"]: e for e in exams}
    if "A" not in papers or "B" not in papers:
        return None
    a, b = papers["A"], papers["B"]
    return {
        "a_exam_id": a["id"],
        "b_exam_id": b["id"],
        "a_student_count": a["total_students"],
        "b_student_count": b["total_students"],
        "balance": "均衡" if abs(a["total_students"] - b["total_students"]) <= 5 else "不均衡",
        "a_time_slot": f"{_date_key(a)}-{a['slot_code']}",
        "b_time_slot": f"{_date_key(b)}-{b['slot_code']}",
    }


@router.get("/courses/{course_id}/detail", response_model=dict)
@router.get("/{course_id}/exams", response_model=dict)
async def get_course_exam_detail(
    course_id: int,
    db: AsyncSession = Depends(get_db),
    source: ResultSource = Depends(result_source),
) -> dict:
    exams = sorted(await read_exams(db, source, course_id=course_id), key=_order)
    if source.version_id is not None:
        course = next(
            (c for c in _rows(source.inputs, "courses") if c.get("id") == course_id), None
        )
        if course is None and exams:
            course = {
                "name": exams[0]["course_name"],
                "course_type": exams[0]["course_type"],
                "needs_ab": any(e["exam_label"] in ("A", "B") for e in exams),
            }
    else:
        course = (
            (
                await db.execute(
                    select(Course.name, Course.course_type, Course.needs_ab).where(
                        Course.id == course_id
                    )
                )
            )
            .mappings()
            .one_or_none()
        )
    if not course:
        raise HTTPException(404, f"课程(id={course_id})不存在")
    return _response(
        course_id=course_id,
        course_name=course["name"],
        course_type=course["course_type"],
        needs_ab=course["needs_ab"],
        exams=exams,
        exam_count=len(exams),
        ab_analysis=_ab_analysis(exams),
    )
