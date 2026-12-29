"""各个考试结果视图共用现行投影与版本快照的读取口径。"""

from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Class, Course, Teacher
from app.models.exam import ExamStatus
from app.schemas.responses import Result
from app.schemas.results import (
    BatchClassScheduleResponse,
    ClassScheduleResponse,
    ClassroomMatrixResponse,
    CourseExamsResponse,
    ExamDetail,
    ExamList,
    OverviewMatrixResponse,
    PatrolMatrixResponse,
    TeacherDayDistributionResponse,
    TeacherGanttResponse,
)
from app.services.result_data import (
    ResultSource,
    day_key,
    distinct_duties,
    exam_order,
    frozen_classes,
    read_exams,
    record_list,
    result_source,
)

router = APIRouter()


def _response(model, **data):
    """损坏的历史记录返回可识别的冲突，避免输出无效内容或字段详情。"""
    try:
        return {"code": 0, "message": "success", "data": model.model_validate(data)}
    except ValidationError as exc:
        raise HTTPException(409, "结果明细不完整，请核对版本和原始资料。") from exc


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


@router.get("/", response_model=Result[ExamList], response_model_exclude_unset=True)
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
    return _response(
        ExamList, total=len(exams), items=exams[skip : skip + limit], skip=skip, limit=limit
    )


@router.get("/{exam_id}", response_model=Result[ExamDetail], response_model_exclude_unset=True)
async def get_exam(
    exam_id: int, db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    exams = await read_exams(db, source, exam_id=exam_id, status=None)
    if not exams:
        raise HTTPException(404, f"考试(id={exam_id})不存在")
    return _response(ExamDetail, **exams[0])


def _day_matrix():
    return {code: [] for code in ("T1", "T2", "T3", "T4")}


@router.get("/overview/matrix", response_model=Result[OverviewMatrixResponse])
async def get_exam_overview_matrix(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    matrix = defaultdict(_day_matrix)
    for exam in await read_exams(db, source):
        if day_key(exam) and exam["slot_code"]:
            matrix[day_key(exam)][exam["slot_code"]].append(
                {
                    **_event(exam),
                    "classrooms": exam["classrooms"],
                    "teachers": exam["teachers"],
                    "total_students": exam["total_students"],
                }
            )
    return _response(OverviewMatrixResponse, matrix=matrix)


def _fixed_names(exam, room):
    return [
        t["teacher_name"]
        for t in exam["fixed_teachers"]
        if t["classroom_id"] == room["classroom_id"]
    ]


@router.get("/classrooms/matrix", response_model=Result[ClassroomMatrixResponse])
async def get_classroom_matrix(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    matrix = defaultdict(lambda: defaultdict(list))
    for e in await read_exams(db, source):
        if not day_key(e) or not e["slot_code"]:
            continue
        for r in e["classrooms"]:
            matrix[r["classroom_name"]][f"{day_key(e)}-{e['slot_code']}"].append(
                {
                    **_event(e),
                    "total_students": r["total_students"],
                    "class_names": [c["class_name"] for c in r["classes"]],
                    "teacher_names": _fixed_names(e, r),
                }
            )
    return _response(ClassroomMatrixResponse, matrix=matrix)


@router.get("/patrol/matrix", response_model=Result[PatrolMatrixResponse])
async def get_patrol_matrix(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    """巡考矩阵按实际节次展示，空白节次不补造记录。"""
    matrix = defaultdict(_day_matrix)
    groups, seen = set(), set()
    for e in await read_exams(db, source):
        day, code = day_key(e), e["slot_code"]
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
        PatrolMatrixResponse,
        matrix=matrix,
        group_colors={g: palette[i % len(palette)] for i, g in enumerate(sorted(groups))},
    )


async def _teacher_events(db, source):
    exams = await read_exams(db, source)
    if source.version_id is not None:
        staff = record_list(source.inputs, "teachers")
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
            "teacher_name": t.get("name") or f"教师{t['id']}",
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


@router.get("/teachers/gantt", response_model=Result[TeacherGanttResponse])
async def get_teacher_gantt(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    return _response(TeacherGanttResponse, teachers=await _teacher_events(db, source))


@router.get("/teachers/day-distribution", response_model=Result[TeacherDayDistributionResponse])
async def get_teacher_day_distribution(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    teachers = []
    for t in await _teacher_events(db, source):
        days = {}
        fixed = 0
        for event in t["events"]:
            fixed += event["role"] == "fixed"
            day = day_key(event)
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
    return _response(TeacherDayDistributionResponse, teachers=teachers)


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
        for cid, group in frozen_classes(source).items():
            classes[cid] = {
                "class_id": cid,
                "class_name": group["name"] or f"班级{cid}",
                "grade": group["grade"],
                "exams": [],
            }
    for e in sorted(await read_exams(db, source), key=exam_order):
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


@router.get("/classes/{class_id}/schedule", response_model=Result[ClassScheduleResponse])
async def get_class_schedule(
    class_id: int, db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    classes = await _class_schedules(db, source, class_id)
    if class_id not in classes:
        raise HTTPException(404, f"班级(id={class_id})不存在")
    return _response(ClassScheduleResponse, **classes[class_id])


@router.get("/classes/batch-schedule", response_model=Result[BatchClassScheduleResponse])
async def get_batch_class_schedule(
    db: AsyncSession = Depends(get_db), source: ResultSource = Depends(result_source)
) -> dict:
    classes = await _class_schedules(db, source)
    return _response(
        BatchClassScheduleResponse,
        classes=sorted(classes.values(), key=lambda g: (-(g["grade"] or 0), g["class_name"])),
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
        "a_time_slot": f"{day_key(a)}-{a['slot_code']}",
        "b_time_slot": f"{day_key(b)}-{b['slot_code']}",
    }


@router.get(
    "/courses/{course_id}/detail",
    response_model=Result[CourseExamsResponse],
    response_model_exclude_unset=True,
)
@router.get(
    "/{course_id}/exams",
    response_model=Result[CourseExamsResponse],
    response_model_exclude_unset=True,
)
async def get_course_exam_detail(
    course_id: int,
    db: AsyncSession = Depends(get_db),
    source: ResultSource = Depends(result_source),
) -> dict:
    exams = sorted(await read_exams(db, source, course_id=course_id), key=exam_order)
    if source.version_id is not None:
        course = next(
            (c for c in record_list(source.inputs, "courses") if c.get("id") == course_id), None
        )
        if course or exams:
            # 有些旧版只保留课程与班级关联，缺失标签就从本版本考试明细读取。
            original = course or {}
            first = exams[0] if exams else {}
            course = {
                "name": original.get("name") or first.get("course_name") or f"课程{course_id}",
                "course_type": original.get("course_type") or first.get("course_type", "major"),
                "needs_ab": original.get(
                    "needs_ab", any(e["exam_label"] in ("A", "B") for e in exams)
                ),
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
        CourseExamsResponse,
        course_id=course_id,
        course_name=course["name"],
        course_type=course["course_type"],
        needs_ab=course["needs_ab"],
        exams=exams,
        exam_count=len(exams),
        ab_analysis=_ab_analysis(exams),
    )
