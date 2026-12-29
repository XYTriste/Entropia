"""把现行投影或单个版本转换为四个导出入口共用的报表。"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Class, Teacher
from app.models.base import CN_TZ
from app.schemas.exports import PatrolTeam, ReportExam, ReportSlot, ScheduleReport, TeacherWorkload
from app.services.current_schedule import duty_key
from app.services.draft_review import draft_review
from app.services.result_data import (
    ResultSource,
    exam_order,
    frozen_classes,
    read_exams,
    record_list,
    result_source,
)
from app.services.schedule_inputs import fingerprint
from app.services.versioning import version_state


@dataclass
class ExportData:
    """Excel 附加的班级年级和教师类别与考试记录来自同一份资料。"""

    report: ScheduleReport
    grades: dict[int, int]
    teacher_types: dict[int, str]
    occupied: dict[int, set[int]]
    slots: dict[int, ReportSlot]


def _check_snapshot(source: ResultSource) -> None:
    snapshot = source.snapshot
    if not snapshot["exams"]:
        raise HTTPException(409, "指定版本没有可供导出的排考明细。")
    if snapshot.get("period_id") != source.period_id:
        raise HTTPException(409, "版本批次与快照不一致。")
    if snapshot.get("format") == 4 or source.period_id is not None:
        if (
            snapshot.get("format") != 4
            or not source.inputs
            or source.inputs.get("period_id") != source.period_id
            or snapshot.get("inputs_checksum") != fingerprint(source.inputs)
            or draft_review(snapshot)["validation_status"] == "unverified"
        ):
            raise HTTPException(409, "版本明细或冻结输入已改变，无法可靠导出。")
    # 不使用当前班级登记总数去猜分班人数，也不把未知监考角色默认为固定。
    exams = record_list(snapshot, "exams")
    scheduled = {e.get("time_slot_id") for e in exams}
    for patrol in record_list(snapshot, "patrol_teachers"):
        ids = patrol.get("teacher_ids")
        names = patrol.get("teacher_names", [])
        if (
            not isinstance(ids, list)
            or not isinstance(names, list)
            or any(type(tid) is not int for tid in ids)
            or len(set(ids)) != len(ids)
            or (names and len(names) != len(ids))
            or patrol.get("time_slot_id") not in scheduled
        ):
            raise HTTPException(409, "版本巡考名单或对应时段不完整。")
    for exam in exams:
        for room in record_list(exam, "classrooms"):
            assignments = record_list(room, "class_assignments")
            if not assignments or any("student_count" not in a for a in assignments):
                raise HTTPException(409, "版本缺少考场分班人数，无法可靠导出。")
            if "class_ids" in room and sorted(room["class_ids"]) != sorted(
                a["class_id"] for a in assignments
            ):
                raise HTTPException(409, "版本班级清单与考场分班明细不一致。")
        posts = record_list(exam, "teachers")
        if not posts or any("role" not in t for t in posts):
            raise HTTPException(409, "版本缺少监考角色，无法可靠导出。")


async def _roster(db: AsyncSession, source: ResultSource):
    if source.version_id is not None:
        staff = record_list(source.inputs, "teachers")
        grades = {
            gid: g["grade"]
            for gid, g in frozen_classes(source).items()
            if type(g.get("grade")) is int
        }
    else:
        staff = (
            (
                await db.execute(
                    select(Teacher.id, Teacher.name, Teacher.teacher_type).where(Teacher.is_active)
                )
            )
            .mappings()
            .all()
        )
        grades = dict((await db.execute(select(Class.id, Class.grade))).all())
    names = {t["id"]: t["name"] for t in staff if t.get("name")}
    kinds = {t["id"]: t["teacher_type"] for t in staff if isinstance(t.get("teacher_type"), str)}
    return names, kinds, grades


def _summarize(exams: list[ReportExam], names: dict):
    slots = {}
    periods = {}
    duties = defaultdict(set)
    occupied = defaultdict(set)
    patrols = defaultdict(dict)
    seen = set()
    fixed_posts = set()
    roles = {}
    booked = set()
    for e in exams:
        slot = e.time_slot
        sid = slot.id
        day = slot.exam_date or slot.day_of_week
        if (
            e.id in seen
            or slots.setdefault(sid, slot) != slot
            or periods.setdefault((day, slot.slot_code), sid) != sid
        ):
            raise HTTPException(409, "考试编号或时段记录重复、冲突。")
        seen.add(e.id)
        # 关系子表没有固定读序，保证现行与历史明细按相同业务键展示。
        e.classrooms.sort(key=lambda room: room.classroom_id)
        e.teachers.sort(key=lambda post: (post.role, post.classroom_id or 0, post.teacher_id))
        rooms = {r.classroom_id for r in e.classrooms}
        if not rooms or len(rooms) != len(e.classrooms):
            raise HTTPException(409, "考试缺少考场或重复使用同一考场。")
        for room in e.classrooms:
            room.classes.sort(key=lambda group: group.class_id)
            room_key = sid, room.classroom_id
            if room_key in booked:
                raise HTTPException(409, "同一考场在同一时段分配多次。")
            booked.add(room_key)
            if room.classes and (
                sum(g.student_count for g in room.classes) != room.total_students
                or len({g.class_id for g in room.classes}) != len(room.classes)
            ):
                raise HTTPException(409, "考场人数与分班明细不一致。")
        if len({t.teacher_id for t in e.teachers}) != len(e.teachers):
            raise HTTPException(409, "同一场考试的监考教师重复。")
        for post in e.teachers:
            tid = post.teacher_id
            half_day = duty_key("patrol", sid, day, slot.slot_code)
            if roles.setdefault((tid, half_day), post.role) != post.role:
                raise HTTPException(409, "同一教师在同一半天兼任固定监考和巡考。")
            if names.setdefault(tid, post.teacher_name) != post.teacher_name:
                raise HTTPException(409, "同一教师的姓名与名单不一致。")
            if post.role == "patrol":
                if post.classroom_id is not None:
                    raise HTTPException(409, "巡考不能绑定固定教室。")
                patrols[sid][tid] = post.teacher_name
            else:
                if post.classroom_id not in rooms:
                    raise HTTPException(409, "固定监考缺少对应考场。")
                if (sid, tid) in fixed_posts:
                    raise HTTPException(409, "同一教师在同一时段重复担任固定监考。")
                fixed_posts.add((sid, tid))
            occupied[tid].add(sid)
            duties[tid].add(duty_key(post.role, sid, day, slot.slot_code))
    teams = [
        PatrolTeam(
            time_slot_id=sid,
            teacher_ids=sorted(team),
            teacher_names=[team[t] for t in sorted(team)],
        )
        for sid, team in patrols.items()
    ]
    loads = []
    for tid, name in sorted(names.items()):
        total = len(duties[tid])
        fixed = sum(key[0] == "fixed" for key in duties[tid])
        loads.append(
            TeacherWorkload.model_validate(
                {
                    "teacher_id": tid,
                    "teacher_name": name,
                    "fixed_count": fixed,
                    "patrol_count": total - fixed,
                    "total_slots": total,
                },
                strict=True,
            )
        )
    return slots, teams, loads, occupied


async def load_export(db: AsyncSession, version_id: int | None = None) -> ExportData:
    """选择一次报表来源。指定版本只读取快照，旧库无批次指针时允许只读现行表。"""
    if db is None:
        raise TypeError("导出需要数据库会话")
    try:
        source = await result_source(db, version_id)
        if version_id is not None:
            _check_snapshot(source)
            status = source.version_status
            expected_period = source.period_id
            rows = await read_exams(db, source, status=None, require_names=True)
        else:
            state = await version_state(db, verify_projection=True)
            if (state.active_id is not None or state.revision) and state.blocked:
                raise HTTPException(409, "现行考表与生效版本不一致，请先核对。")
            expected_period = state.period_id
            version_id = state.active_id
            status = "published" if version_id is not None else None
            # 先读取完整投影再核对批次，避免时段异常改绑后静默漏导。
            rows = await read_exams(db, source)

        rows.sort(key=lambda e: (*exam_order(e), e["id"]))
        exams = [ReportExam.model_validate(e, strict=True) for e in rows]
        periods = {e.time_slot.period_id for e in exams}
        if len(periods) > 1 or (expected_period is not None and periods != {expected_period}):
            raise HTTPException(409, "考试时段与批次不一致，无法完整导出。")
        if len({e.time_slot.exam_date is None for e in exams}) > 1:
            raise HTTPException(409, "考表混合使用周模板和实际日期，无法可靠统计工作量。")
        names, kinds, grades = await _roster(db, source)
        for row in rows:
            for post in row["teachers"]:
                if isinstance(post.get("teacher_type"), str):
                    kinds[post["teacher_id"]] = post["teacher_type"]
        slots, teams, loads, occupied = _summarize(exams, names)
        report = ScheduleReport(
            export_time=datetime.now(CN_TZ).isoformat(),
            version_id=version_id,
            version_status=status,
            period_id=next(iter(periods), expected_period),
            total_exams=len(exams),
            exams=exams,
            patrol_teachers=teams,
            teacher_workload=loads,
        )
        return ExportData(report, grades, kinds, occupied, slots)
    except SQLAlchemyError as exc:
        raise HTTPException(409, "无法读取完整的考试明细，已取消导出。") from exc
    except (
        ValueError,
        TypeError,
        LookupError,
        AttributeError,
        RecursionError,
        OverflowError,
    ) as exc:
        raise HTTPException(
            409, "考试明细不完整或含无效的编号、时间、卷别、人数或岗位，无法可靠导出。"
        ) from exc
