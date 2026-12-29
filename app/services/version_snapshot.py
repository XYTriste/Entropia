"""把逐场、逐室明细与引擎对象双向转换。每次写正式表前从当前资料重新计算。"""

from fastapi import HTTPException

from app.engine import models as em
from app.engine.validation import validate_schedule
from app.services.draft_review import record_review
from app.services.schedule_inputs import Inputs, canonical, fingerprint


def details(inputs: Inputs, exams, patrols) -> dict:
    courses = {c.id: c for c in inputs.courses}
    groups = {l.class_id: l.class_ for c in courses.values() for l in c.class_links}
    rooms = {r.id: r for r in inputs.classrooms}
    staff = {t.id: t for t in inputs.teachers}
    slots = {s.id: s for s in inputs.slots}
    papers = []
    for exam in exams:
        slot = slots[exam.time_slot_id]
        course = courses[exam.course_id]
        papers.append(
            {
                "exam_id": exam.id,
                "course_id": course.id,
                "course_name": course.name,
                "course_type": course.course_type,
                "exam_label": exam.exam_label,
                "is_locked": exam.is_locked,
                "time_slot_id": slot.id,
                "exam_date": slot.exam_date,
                "day_of_week": slot.day_of_week,
                "slot_code": slot.slot_code,
                "start_time": slot.start_time,
                "end_time": slot.end_time,
                "classrooms": [
                    {
                        "classroom_id": r.classroom_id,
                        "classroom_name": rooms[r.classroom_id].name,
                        "capacity": rooms[r.classroom_id].capacity,
                        "student_count": r.total_students,
                        "class_ids": [a.class_id for a in r.class_assignments],
                        "class_assignments": [
                            {
                                "class_id": a.class_id,
                                "class_name": groups[a.class_id].name,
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
                        "teacher_name": staff[t.teacher_id].name,
                        "teacher_type": staff[t.teacher_id].teacher_type,
                        "max_slots": staff[t.teacher_id].max_slots,
                        "role": t.role,
                        "classroom_id": t.classroom_id,
                        "patrol_group_name": t.patrol_group_name,
                    }
                    for t in exam.teacher_assignments
                ],
            }
        )
    return {
        "exams": papers,
        "patrol_teachers": [
            {
                "time_slot_id": p.time_slot_id,
                "teacher_ids": p.teacher_ids,
                "teacher_names": [staff[i].name for i in p.teacher_ids],
            }
            for p in patrols
        ],
    }


def make_snapshot(inputs, frozen, result, *, scope, kind, revision, parent_id, checked_courses):
    snapshot = {
        "format": 4,
        "engine_version": frozen["engine_version"],
        "period_id": inputs.period_id,
        "parent_version_id": parent_id,
        "base_revision": revision,
        "kind": kind,
        "inputs_checksum": fingerprint(frozen),
        "scope": scope,
        "success": result.success,
        "solve_time": result.solve_time,
        **details(inputs, result.raw_exams, result.patrol_teachers),
    }
    record_review(
        snapshot,
        result.validation,
        course_ids=sorted(c.id for c in checked_courses),
        **inputs.rules(frozen["overrides"]),
    )
    return snapshot


def _positive(value):
    if type(value) is not int or not 0 < value <= 2147483647:
        raise ValueError("编号或人数无效")
    return value


def decode(inputs: Inputs, snapshot: dict):
    """只从编号和原始分配关系构造引擎对象，时间与资源属性均以本次读库为准。"""
    courses = {c.id: c for c in inputs.courses}
    slots = {s.id: s for s in inputs.slots}
    exams = []
    patrols = []
    for row in snapshot["exams"]:
        eid = _positive(row["exam_id"])
        course = courses[_positive(row["course_id"])]
        slot = slots[_positive(row["time_slot_id"])]
        if not isinstance(row["is_locked"], bool) or row["exam_label"] not in (None, "A", "B"):
            raise ValueError("考试锁定状态或卷别无效")
        exam = em.Exam(
            eid,
            course.id,
            slot.id,
            row["exam_label"],
            "scheduled",
            course,
            time_slot=slot,
            is_locked=row["is_locked"],
        )
        for room in row["classrooms"]:
            groups = [
                em.ExamClassroomClass(_positive(g["class_id"]), _positive(g["student_count"]))
                for g in room["class_assignments"]
            ]
            exam.classroom_assignments.append(
                em.ExamClassroom(
                    eid, _positive(room["classroom_id"]), _positive(room["student_count"]), groups
                )
            )
        for post in row["teachers"]:
            rid = post.get("classroom_id")
            if rid is not None:
                _positive(rid)
            exam.teacher_assignments.append(
                em.ExamTeacher(
                    eid,
                    _positive(post["teacher_id"]),
                    post["role"],
                    rid,
                    post.get("patrol_group_name"),
                )
            )
        exams.append(exam)
    for row in snapshot["patrol_teachers"]:
        slot = slots[_positive(row["time_slot_id"])]
        patrols.append(
            em.PatrolResult(
                slot.id,
                slot.day_of_week,
                slot.slot_code,
                [_positive(tid) for tid in row["teacher_ids"]],
            )
        )
    return exams, patrols


def recheck(inputs: Inputs, frozen: dict, snapshot: dict, *, editing=False):
    """复查全部启用课程。历史报告只能用于展示，不能跳过硬约束。"""
    try:
        exams, patrols = decode(inputs, snapshot)
        rules = inputs.rules(frozen["overrides"])
        report = validate_schedule(
            courses=inputs.courses,
            classrooms=inputs.classrooms,
            teachers=inputs.teachers,
            time_slots=inputs.slots,
            exams=exams,
            patrol_teachers=patrols,
            **rules,
        )
        if not report.valid:
            issue = report.issues[0]
            raise HTTPException(409, f"硬约束复核失败，{issue.code} {issue.message}")
        rows = details(inputs, exams, patrols)
        context = dict(course_ids=[c.id for c in inputs.courses], **rules)
        if editing:
            snapshot.update(rows, success=True)
            record_review(snapshot, report, **context)
        elif any(canonical(snapshot[k]) != canonical(v) for k, v in rows.items()) or snapshot[
            "validation_context"
        ] != {"schema": 1, **context}:
            raise HTTPException(409, "版本的日期、资源明细或校验规则与输入不一致")
        return exams, patrols
    except (KeyError, ValueError, TypeError, AttributeError, IndexError) as exc:
        raise HTTPException(409, "排考明细不完整或引用了无效的课程、时段、教师或考场") from exc
