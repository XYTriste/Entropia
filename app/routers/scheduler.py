"""
考试排考系统 - 排考引擎路由

提供排考引擎的触发、状态查询、版本管理:
- 触发自动排考
- 查询排考状态
- 生成排考草稿，显示校验状态
- 排考历史版本列表
- 版本详情
- 保护已发布和归档版本，暂停发布与回滚
"""

import json
import logging
import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.classroom import Classroom
from app.models.class_ import Class
from app.models.course import Course, CourseType
from app.models.student import Student
from app.models.course_class import CourseClass
from app.models.schedule_config import ScheduleConfig
from app.models.schedule_version import ScheduleVersion, ScheduleVersionStatus
from app.models.teacher import Teacher
from app.models.time_slot import TimeSlot
from app.services.data_guard import lock_schedule_inputs
from app.services.draft_review import draft_review, record_review
from app.services.publication_guard import publication_block_reason, read_snapshot

router = APIRouter()
logger = logging.getLogger(__name__)

# 排考任务内存存储 (生产环境应使用 Redis)
_scheduler_jobs: dict[str, dict[str, Any]] = {}


# ============================================================
# 请求模型
# ============================================================


class ScheduleRunRequest(BaseModel):
    """运行排考引擎请求"""
    course_ids: list[int] | None = Field(None, description="指定排考的课程ID列表 (None=全部)")
    strategy: Literal["full", "public_only", "major_only"] = Field("full", description="策略: full / public_only / major_only")
    fixed_teachers_per_room: int | None = Field(None, ge=1, le=2, description="每教室固定监考人数 (None=使用数据库配置)")
    enable_max_days_constraint: bool | None = Field(None, description="是否启用最大监考天数约束 (None=使用数据库配置)")
    enable_day_continuity_constraint: bool | None = Field(None, description="是否启用日期连续性约束 (None=使用数据库配置)")
    max_days: int | None = Field(None, ge=1, le=5, description="最大监考天数上限 (None=使用数据库配置或引擎自动计算)")
    exam_start_date: Optional[date] = Field(None, description="考试起始日期 (None=使用数据库配置)")
    exam_weeks: Optional[int] = Field(None, ge=1, le=4, description="考试周数 (None=使用数据库配置)")


# ============================================================
# 辅助函数
# ============================================================


async def _load_scheduler_data(db: AsyncSession, course_ids: list[int] | None = None):
    """加载排考引擎所需数据"""
    query = select(Course).where(Course.is_active.is_(True))
    if course_ids:
        query = query.where(Course.id.in_(course_ids))
    # 同一会话中基础资料可能刚刚编辑过，必须刷新先前加载的班级关联。
    courses = (await db.scalars(
        query.options(selectinload(Course.class_links).selectinload(CourseClass.class_))
        .execution_options(populate_existing=True)
    )).all()

    result = await db.execute(select(Classroom).where(Classroom.is_active == True))
    classrooms = result.scalars().all()

    result = await db.execute(select(Teacher).where(Teacher.is_active == True))
    teachers = result.scalars().all()

    result = await db.execute(select(TimeSlot).order_by(TimeSlot.id))
    time_slots = result.scalars().all()

    return courses, classrooms, teachers, time_slots


async def _roster(db: AsyncSession, courses: Sequence[Course]) -> dict[int, list[int]]:
    class_ids = {link.class_id for course in courses for link in course.class_links}
    members: dict[int, list[int]] = defaultdict(list)
    for class_id, sid in await db.execute(
        select(Student.class_id, Student.id).where(Student.class_id.in_(class_ids)).order_by(Student.id)
    ):
        members[class_id].append(sid)
    return dict(members)


async def _draft_inputs_unchanged(
    db: AsyncSession, req: ScheduleRunRequest, courses: Sequence[Course],
    classrooms: Sequence[Classroom], teachers: Sequence[Teacher], slots: Sequence[TimeSlot],
    members: dict[int, list[int]], config: ScheduleConfig | None,
) -> bool:
    """短事务复查实际参与排考的字段，避免将旧结论附在变更后的资料上。"""
    await lock_schedule_inputs(db, exclusive=True)
    course_filter = Course.is_active.is_(True)
    if req.course_ids:
        course_filter &= Course.id.in_(req.course_ids)
    if req.strategy != "full":
        course_filter &= Course.course_type == CourseType(req.strategy.removesuffix("_only"))
    links = [link for c in courses for link in c.class_links]
    classes = [link.class_ for link in links]
    checks = [
        (courses, course_filter, (Course.id, Course.name, Course.course_type, Course.needs_ab,
                                   Course.dept_assigned_date, Course.dept_assigned_time_slot_id)),
        (links, CourseClass.course_id.in_([c.id for c in courses]),
         (CourseClass.id, CourseClass.course_id, CourseClass.class_id, CourseClass.grade)),
        (classes, Class.id.in_([c.id for c in classes]),
         (Class.id, Class.name, Class.grade, Class.major_id, Class.student_count)),
        (classrooms, Classroom.is_active.is_(True),
         (Classroom.id, Classroom.name, Classroom.capacity, Classroom.room_type, Classroom.floor)),
        (teachers, Teacher.is_active.is_(True),
         (Teacher.id, Teacher.name, Teacher.teacher_type, Teacher.max_slots)),
        (slots, True, (TimeSlot.id, TimeSlot.exam_date, TimeSlot.day_of_week, TimeSlot.slot_code,
                       TimeSlot.start_time, TimeSlot.end_time, TimeSlot.is_continuous)),
    ]
    for rows, condition, columns in checks:
        expected = {tuple(getattr(row, col.key) for col in columns) for row in rows}
        current = await db.execute(select(*columns).where(condition))
        if expected != {tuple(row) for row in current}:
            return False
    config_columns = [col for col in ScheduleConfig.__table__.columns
                      if col.key not in {"created_at", "updated_at"}]
    current_config = (await db.execute(
        select(*config_columns).order_by(ScheduleConfig.id.desc()).limit(1)
    )).first()
    previous = tuple(getattr(config, col.key) for col in config_columns) if config else None
    if previous != current_config:
        return False
    return members == await _roster(db, courses)


# ============================================================
# 触发排考
# ============================================================


@router.post("/run", response_model=dict)
async def run_scheduler(
    req: ScheduleRunRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """触发自动排考"""
    job_id = str(uuid.uuid4())

    _scheduler_jobs[job_id] = {
        "job_id": job_id,
        "status": "running",
        "created_at": datetime.now().isoformat(),
        "result": None,
    }

    try:
        courses, classrooms, teachers, time_slots = await _load_scheduler_data(
            db, req.course_ids
        )

        if not courses:
            _scheduler_jobs[job_id]["status"] = "failed"
            _scheduler_jobs[job_id]["error"] = "没有可用的课程"
            return {"code": 0, "message": "success", "data": _scheduler_jobs[job_id]}

        if req.course_ids and (
            len(courses) != len(req.course_ids) or {c.id for c in courses} != set(req.course_ids)
        ):
            _scheduler_jobs[job_id].update(status="failed", error="所选课程重复、不存在或已停用")
            return {"code": 0, "message": "排考未启动", "data": _scheduler_jobs[job_id]}

        if not classrooms:
            _scheduler_jobs[job_id]["status"] = "failed"
            _scheduler_jobs[job_id]["error"] = "没有可用的教室"
            return {"code": 0, "message": "success", "data": _scheduler_jobs[job_id]}

        if not time_slots:
            _scheduler_jobs[job_id]["status"] = "failed"
            _scheduler_jobs[job_id]["error"] = "没有可用的时段"
            return {"code": 0, "message": "success", "data": _scheduler_jobs[job_id]}

        # 过滤出带 exam_date 的生成记录（排除模板记录）
        generated_slots = [ts for ts in time_slots if ts.exam_date is not None]

        # 读取排考配置
        config_result = await db.execute(select(ScheduleConfig).order_by(ScheduleConfig.id.desc()).limit(1))
        config = config_result.scalar_one_or_none()

        # 校验/确定考试起始日期和周数
        if generated_slots:
            # 有已生成时段：自动从时段推断起始日期和周数
            exam_start_date = min(ts.exam_date for ts in generated_slots)
            exam_weeks = len(generated_slots) // 20
        else:
            # 无已生成时段：从请求或配置获取
            exam_start_date = req.exam_start_date
            exam_weeks = req.exam_weeks
            if exam_start_date is None:
                exam_start_date = config.exam_start_date if config else None
            if exam_weeks is None:
                exam_weeks = config.exam_weeks if config else 1

        expected_count = exam_weeks * 20

        if len(generated_slots) != expected_count:
            _scheduler_jobs[job_id]["status"] = "failed"
            _scheduler_jobs[job_id]["error"] = (
                f"考试时段未正确生成。当前有 {len(generated_slots)} 个生成时段，"
                f"但期望 {expected_count} 个（{exam_weeks} 周）。"
                f"请先调用 /time-slots/generate 生成时段。"
            )
            return {"code": 0, "message": "success", "data": _scheduler_jobs[job_id]}

        # 直接调用 run 时同样检查日历，避免忽略用户请求改用旧日期。
        if (
            not exam_start_date
            or exam_start_date.weekday() != 0
            or not 1 <= exam_weeks <= 4
            or (req.exam_start_date is not None and req.exam_start_date != exam_start_date)
            or (req.exam_weeks is not None and req.exam_weeks != exam_weeks)
        ):
            _scheduler_jobs[job_id].update(status="failed", error="考试起始日期或周数与已有日历不一致")
            return {"code": 0, "message": "排考未启动", "data": _scheduler_jobs[job_id]}
        expected = {
            (7 * week + day, day + 1, f"T{period}")
            for week in range(exam_weeks)
            for day in range(5)
            for period in range(1, 5)
        }
        actual = {
            ((slot.exam_date - exam_start_date).days, slot.day_of_week, slot.slot_code)
            for slot in generated_slots
        }
        if actual != expected:
            _scheduler_jobs[job_id].update(status="failed", error="考试日历有缺失、重复或错位的时段")
            return {"code": 0, "message": "排考未启动", "data": _scheduler_jobs[job_id]}

        # 构建模板 -> 生成时段的映射（用于公共课映射）
        template_slots = {ts.id: ts for ts in time_slots if ts.exam_date is None}
        # 按 (day_of_week, slot_code) 分组生成记录，取 exam_date 最小者（第一周）
        generated_slot_map: dict[tuple[int, str], TimeSlot] = {}
        for ts in sorted(generated_slots, key=lambda x: x.exam_date):
            key = (ts.day_of_week, ts.slot_code)
            if key not in generated_slot_map:
                generated_slot_map[key] = ts

        if req.strategy == "public_only":
            courses = [c for c in courses if c.course_type.value == "public"]
        elif req.strategy == "major_only":
            courses = [c for c in courses if c.course_type.value == "major"]
        if not courses:
            _scheduler_jobs[job_id].update(status="failed", error="所选范围内没有可排课程")
            return {"code": 0, "message": "排考未启动", "data": _scheduler_jobs[job_id]}

        from app.engine.models import Class as EngineClass
        from app.engine.models import Classroom as EngineClassroom
        from app.engine.models import Course as EngineCourse
        from app.engine.models import CourseClass as EngineCourseClass
        from app.engine.models import Teacher as EngineTeacher
        from app.engine.models import TimeSlot as EngineTimeSlot
        from app.engine.scheduler import SchedulingEngine

        fixed_teachers_per_room = req.fixed_teachers_per_room
        if fixed_teachers_per_room is None:
            fixed_teachers_per_room = config.fixed_teachers_per_room if config else 2
        patrol_teacher_count = config.patrol_teacher_count_per_slot_pair if config else 2
        patrol_group_rules = json.loads(config.patrol_group_rules) if config and config.patrol_group_rules else None
        classroom_priority_rules = json.loads(config.classroom_priority_rules) if config and config.classroom_priority_rules else None
        enable_max_days_constraint = req.enable_max_days_constraint
        if enable_max_days_constraint is None:
            enable_max_days_constraint = config.enable_max_days_constraint if config else True
        enable_day_continuity_constraint = req.enable_day_continuity_constraint
        if enable_day_continuity_constraint is None:
            enable_day_continuity_constraint = config.enable_day_continuity_constraint if config else True
        max_days = req.max_days
        if max_days is None:
            max_days = config.max_days if config else None

        ab_major_preference = config.ab_major_preference if config else False
        ab_major_tolerance = config.ab_major_tolerance if config else 0.15

        engine = SchedulingEngine(
            max_solve_time=300,
            fixed_teachers_per_room=fixed_teachers_per_room,
            patrol_teacher_count=patrol_teacher_count,
            patrol_group_rules=patrol_group_rules,
            classroom_priority_rules=classroom_priority_rules,
            enable_max_days_constraint=enable_max_days_constraint,
            enable_day_continuity_constraint=enable_day_continuity_constraint,
            max_days=max_days,
            ab_major_preference=ab_major_preference,
            ab_major_tolerance=ab_major_tolerance,
        )

        if any(link.class_ is None for c in courses for link in c.class_links):
            _scheduler_jobs[job_id].update(status="failed", error="课程关联班级缺失")
            return {"code": 0, "message": "排考未启动", "data": _scheduler_jobs[job_id]}
        members = await _roster(db, courses)
        engine_courses = []
        for c in courses:
            dept_slot_id = c.dept_assigned_time_slot_id or 0
            # 如果公共课指定了模板时段，映射到第一周的对应生成时段
            if dept_slot_id and dept_slot_id in template_slots:
                tmpl = template_slots[dept_slot_id]
                mapped = generated_slot_map.get((tmpl.day_of_week, tmpl.slot_code))
                if mapped:
                    dept_slot_id = mapped.id
                else:
                    _scheduler_jobs[job_id]["status"] = "failed"
                    _scheduler_jobs[job_id]["error"] = (
                        f"公共课 '{c.name}' 指定的时段 ({tmpl.day_of_week} {tmpl.slot_code}) "
                        f"在生成的考试时段中不存在。请检查起始日期和周数设置。"
                    )
                    return {"code": 0, "message": "success", "data": _scheduler_jobs[job_id]}

            ec = EngineCourse(
                id=c.id,
                name=c.name,
                course_type=c.course_type.value,
                needs_ab=c.needs_ab,
                dept_assigned_date=c.dept_assigned_date,
                dept_assigned_time_slot_id=dept_slot_id,
            )
            for cc in c.class_links:
                if cc.class_:
                    ec.class_links.append(EngineCourseClass(
                        course_id=c.id,
                        class_id=cc.class_id,
                        class_=EngineClass(
                            id=cc.class_.id,
                            name=cc.class_.name,
                            student_count=cc.class_.student_count,
                            grade=cc.class_.grade,
                            major_id=cc.class_.major_id,
                            student_ids=tuple(members.get(cc.class_id, ())),
                        ),
                        grade=cc.grade,
                    ))
            engine_courses.append(ec)

        engine_classrooms = [
            EngineClassroom(
                id=r.id, name=r.name, capacity=r.capacity,
                room_type=r.room_type.value, floor=r.floor,
                is_active=r.is_active,
            )
            for r in classrooms
        ]
        engine_teachers = [
            EngineTeacher(
                id=t.id, name=t.name, teacher_type=t.teacher_type.value,
                max_slots=t.max_slots,
            )
            for t in teachers
        ]
        engine_time_slots = [
            EngineTimeSlot(
                id=ts.id, day_of_week=ts.day_of_week,
                slot_code=ts.slot_code, start_time=ts.start_time,
                end_time=ts.end_time, is_continuous=ts.is_continuous,
                exam_date=ts.exam_date.isoformat() if ts.exam_date else None,
            )
            for ts in generated_slots
        ]

        schedule_result = engine.run(
            courses=engine_courses,
            classrooms=engine_classrooms,
            teachers=engine_teachers,
            time_slots=engine_time_slots,
            exam_start_date=exam_start_date,
            exam_weeks=exam_weeks,
        )

        if not await _draft_inputs_unchanged(
            db, req, courses, classrooms, teachers, time_slots, members, config
        ):
            await db.rollback()
            job = _scheduler_jobs[job_id]
            job["status"] = "failed"
            job["error"] = "排考期间基础资料已删除或变更，或考试日历、配置已调整，请重新生成草稿"
            return {"code": 0, "message": "排考失败", "data": job}

        # 构建名称映射，用于生成自包含快照
        class_map = {cc.class_id: cc.class_ for c in courses for cc in c.class_links}
        classroom_map = {c.id: c for c in classrooms}
        teacher_map = {t.id: t for t in teachers}
        slot_map = {ts.id: ts for ts in generated_slots}

        version_no = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        # 使用原始 Exam 对象生成 snapshot，保留 A/B 卷独立记录及 classroom_id
        # 快照增加冗余名称/时间字段，使其自包含（后续从快照构建视图无需查库）
        snapshot = {
            "scope": {"strategy": req.strategy, "course_ids": req.course_ids},
            "success": schedule_result.success,
            "exams": [
                {
                    "exam_id": exam.id,
                    "course_id": exam.course_id,
                    "course_name": exam.course.name if exam.course else "",
                    "course_type": exam.course.course_type if exam.course else "major",
                    "time_slot_id": exam.time_slot_id,
                    "exam_date": slot_map[exam.time_slot_id].exam_date.isoformat(),
                    "day_of_week": slot_map[exam.time_slot_id].day_of_week,
                    "slot_code": slot_map[exam.time_slot_id].slot_code,
                    "start_time": slot_map[exam.time_slot_id].start_time,
                    "end_time": slot_map[exam.time_slot_id].end_time,
                    "exam_label": exam.exam_label,
                    "classrooms": [
                        {
                            "classroom_id": ec.classroom_id,
                            "classroom_name": classroom_map.get(ec.classroom_id).name if classroom_map.get(ec.classroom_id) else f"教室{ec.classroom_id}",
                            "capacity": classroom_map.get(ec.classroom_id).capacity if classroom_map.get(ec.classroom_id) else 0,
                            "student_count": ec.total_students,
                            "class_ids": [ca.class_id for ca in ec.class_assignments],
                            "class_assignments": [
                                {
                                    "class_id": ca.class_id,
                                    "class_name": class_map.get(ca.class_id).name if class_map.get(ca.class_id) else f"班级{ca.class_id}",
                                    "student_count": ca.student_count,
                                }
                                for ca in ec.class_assignments
                            ],
                        }
                        for ec in exam.classroom_assignments
                    ],
                    "teachers": [
                        {
                            "teacher_id": et.teacher_id,
                            "teacher_name": teacher_map.get(et.teacher_id).name if teacher_map.get(et.teacher_id) else f"教师{et.teacher_id}",
                            "teacher_type": teacher_map.get(et.teacher_id).teacher_type.value if teacher_map.get(et.teacher_id) else None,
                            "max_slots": teacher_map.get(et.teacher_id).max_slots if teacher_map.get(et.teacher_id) else 5,
                            "role": et.role,
                            "classroom_id": et.classroom_id,
                            "patrol_group_name": getattr(et, "patrol_group_name", None),
                        }
                        for et in exam.teacher_assignments
                    ],
                }
                for exam in schedule_result.raw_exams
            ],
            "patrol_teachers": [
                {
                    "time_slot_id": pr.time_slot_id,
                    "teacher_ids": pr.teacher_ids,
                    "teacher_names": [
                        teacher_map.get(tid).name if teacher_map.get(tid) else f"教师{tid}"
                        for tid in pr.teacher_ids
                    ],
                }
                for pr in schedule_result.patrol_teachers
            ],
            "solve_time": schedule_result.solve_time,
        }

        record_review(
            snapshot, schedule_result.validation,
            course_ids=sorted(c.id for c in courses),
            fixed_teachers_per_room=fixed_teachers_per_room,
            patrol_teacher_count=patrol_teacher_count,
            max_days=engine.effective_max_days(engine_time_slots),
        )

        version = ScheduleVersion(
            version_no=version_no,
            status=ScheduleVersionStatus.DRAFT,
            description=f"自动排考结果 (策略: {req.strategy}, 课程数: {len(courses)})",
            data_snapshot=json.dumps(snapshot, ensure_ascii=False),
            created_at=datetime.now(),
        )
        db.add(version)
        await db.commit()
        await db.refresh(version)

        _scheduler_jobs[job_id]["status"] = "completed" if schedule_result.success else "completed_with_violations"
        _scheduler_jobs[job_id]["result"] = {
            **draft_review(snapshot),
            "version_id": version.id,
            "version_no": version_no,
            "success": schedule_result.success,
            "exams_scheduled": len(schedule_result.exams),
            "violations": snapshot["violations"],
            "solve_time": f"{schedule_result.solve_time:.2f}s",
        }

        return {"code": 0, "message": "success", "data": _scheduler_jobs[job_id]}

    except Exception:
        await db.rollback()
        logger.exception("生成排考草稿失败，任务 %s", job_id)
        _scheduler_jobs[job_id]["status"] = "failed"
        _scheduler_jobs[job_id]["error"] = "生成排考草稿失败，请联系管理员查看日志"
        return {"code": 0, "message": "排考失败", "data": _scheduler_jobs[job_id]}


# ============================================================
# 查询排考状态
# ============================================================


@router.get("/status/{job_id}", response_model=dict)
async def get_scheduler_status(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """查询排考任务状态"""
    job = _scheduler_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"排考任务(id={job_id})不存在")
    return {"code": 0, "message": "success", "data": job}


# ============================================================
# 应用排考结果
# ============================================================


async def _get_version(
    db: AsyncSession, version_id: int, *, for_update: bool = False
) -> ScheduleVersion:
    version = await db.get(ScheduleVersion, version_id, with_for_update=for_update)
    if not version:
        raise HTTPException(status_code=404, detail=f"排考版本(id={version_id})不存在")
    return version


@router.post("/apply/{version_id}", response_model=dict)
async def apply_schedule_version(
    version_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """保留发布接口以解释拒绝原因。生成时的范围校验不能授权覆盖现行考表。"""
    version = await _get_version(db, version_id)
    if version.status != ScheduleVersionStatus.DRAFT:
        raise HTTPException(status_code=409, detail="已发布或归档的版本不能重新应用")
    snapshot = read_snapshot(version.data_snapshot)
    status = draft_review(snapshot)["validation_status"]
    if status == "failed":
        raise HTTPException(status_code=409, detail="草稿未通过硬约束校验，禁止发布")
    if status == "passed":
        scope = snapshot.get("scope") or {}
        if scope.get("strategy") != "full" or scope.get("course_ids") is not None:
            raise HTTPException(status_code=409, detail="局部排考只能保存为草稿")
        raise HTTPException(status_code=409, detail="仅在生成时通过校验，发布前复核与回滚尚未开放")
    reason = await publication_block_reason(db, version.data_snapshot)
    raise HTTPException(status_code=409, detail=f"未校验，禁止发布。{reason}")


def _version_data(version: ScheduleVersion, *, include_snapshot: bool = False) -> dict:
    snapshot = read_snapshot(version.data_snapshot)
    data = {
        "id": version.id,
        "version_no": version.version_no,
        "status": version.status.value,
        "description": version.description,
        "created_at": version.created_at.isoformat() if version.created_at else None,
        "success": snapshot.get("success") if snapshot else None,
        **draft_review(snapshot, include_report=include_snapshot),
    }
    if include_snapshot:
        data["snapshot"] = snapshot
    return data


@router.get("/versions", response_model=dict)
async def list_schedule_versions(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取排考历史版本列表。求解成功与是否通过独立校验分别展示。"""
    versions = (
        await db.scalars(
            select(ScheduleVersion).order_by(ScheduleVersion.created_at.desc())
        )
    ).all()
    return {
        "code": 0,
        "message": "success",
        "data": {"total": len(versions), "items": [_version_data(v) for v in versions]},
    }


@router.get("/versions/{version_id}", response_model=dict)
async def get_schedule_version(
    version_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取排考版本详情。"""
    version = await _get_version(db, version_id)
    return {
        "code": 0,
        "message": "success",
        "data": _version_data(version, include_snapshot=True),
    }


@router.post("/rollback/{version_id}", response_model=dict)
async def rollback_schedule_version(
    version_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """历史快照还不能完整恢复现行考表、巡考及教师负荷，暂停回滚。"""
    await _get_version(db, version_id)
    raise HTTPException(
        status_code=409, detail="版本回滚已停用，暂不支持完整恢复现行考表"
    )


@router.delete("/versions/{version_id}", response_model=dict)
async def delete_schedule_version(
    version_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """仅允许删除草稿，保留所有发布及归档记录。"""
    version = await _get_version(db, version_id, for_update=True)
    if version.status != ScheduleVersionStatus.DRAFT:
        raise HTTPException(status_code=409, detail="已发布或归档的排考版本不可删除")
    await db.delete(version)
    await db.commit()
    return {"code": 0, "message": "草稿已删除", "data": {"deleted_exams": 0}}


# ============================================================
# 排考配置管理
# ============================================================


class ScheduleConfigUpdate(BaseModel):
    """更新排考配置请求"""
    fixed_teachers_per_room: int = Field(2, ge=1, le=2, description="每教室固定监考人数")
    patrol_teacher_count_per_slot_pair: int = Field(2, ge=1, le=5, description="每时段对流动监考人数")
    patrol_group_rules: list[dict] = Field(default_factory=list, description="流动监考分组规则")
    classroom_priority_rules: list[dict] = Field(default_factory=list, description="教室优先级规则")
    enable_max_days_constraint: bool = Field(True, description="是否启用最大监考天数约束")
    enable_day_continuity_constraint: bool = Field(True, description="是否启用日期连续性约束")
    max_days: int = Field(3, ge=1, le=5, description="最大监考天数上限")
    exam_start_date: Optional[date] = Field(None, description="考试起始日期")
    exam_weeks: int = Field(1, ge=1, le=4, description="考试周数")
    ab_major_preference: bool = Field(False, description="AB卷同专业集中偏好")
    ab_major_tolerance: float = Field(0.15, ge=0.0, le=1.0, description="AB卷同专业集中人数均衡容忍度")


@router.get("/config", response_model=dict)
async def get_schedule_config(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取排考配置"""
    result = await db.execute(select(ScheduleConfig).order_by(ScheduleConfig.id.desc()).limit(1))
    config = result.scalar_one_or_none()
    if not config:
        return {
            "code": 0,
            "message": "success",
            "data": {
                "fixed_teachers_per_room": 2,
                "patrol_teacher_count_per_slot_pair": 2,
                "patrol_group_rules": [
                    {"group_name": "流动监考5-2和理东二", "patterns": ["5-2*", "理东二"]},
                    {"group_name": "流动监考5-3", "patterns": ["5-3*"]},
                ],
                "classroom_priority_rules": [
                    {"priority": 1, "patterns": ["5-2*"]},
                    {"priority": 2, "patterns": ["5-3*"]},
                ],
                "enable_max_days_constraint": True,
                "enable_day_continuity_constraint": True,
                "max_days": 3,
                "exam_start_date": None,
                "exam_weeks": 1,
                "ab_major_preference": False,
                "ab_major_tolerance": 0.15,
            },
        }
    import json
    return {
        "code": 0,
        "message": "success",
        "data": {
            "fixed_teachers_per_room": config.fixed_teachers_per_room,
            "patrol_teacher_count_per_slot_pair": config.patrol_teacher_count_per_slot_pair,
            "patrol_group_rules": json.loads(config.patrol_group_rules) if config.patrol_group_rules else [],
            "classroom_priority_rules": json.loads(config.classroom_priority_rules) if config.classroom_priority_rules else [],
            "enable_max_days_constraint": config.enable_max_days_constraint,
            "enable_day_continuity_constraint": config.enable_day_continuity_constraint,
            "max_days": config.max_days,
            "exam_start_date": config.exam_start_date.isoformat() if config.exam_start_date else None,
            "exam_weeks": config.exam_weeks,
            "ab_major_preference": config.ab_major_preference,
            "ab_major_tolerance": config.ab_major_tolerance,
        },
    }


@router.put("/config", response_model=dict)
async def update_schedule_config(
    req: ScheduleConfigUpdate,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """更新排考配置"""
    import json
    result = await db.execute(select(ScheduleConfig).order_by(ScheduleConfig.id.desc()).limit(1))
    config = result.scalar_one_or_none()
    if not config:
        config = ScheduleConfig()
        db.add(config)

    config.fixed_teachers_per_room = req.fixed_teachers_per_room
    config.patrol_teacher_count_per_slot_pair = req.patrol_teacher_count_per_slot_pair
    config.patrol_group_rules = json.dumps(req.patrol_group_rules, ensure_ascii=False)
    config.classroom_priority_rules = json.dumps(req.classroom_priority_rules, ensure_ascii=False)
    config.enable_max_days_constraint = req.enable_max_days_constraint
    config.enable_day_continuity_constraint = req.enable_day_continuity_constraint
    config.max_days = req.max_days
    config.exam_start_date = req.exam_start_date
    config.exam_weeks = req.exam_weeks
    config.ab_major_preference = req.ab_major_preference
    config.ab_major_tolerance = req.ab_major_tolerance

    await db.commit()
    await db.refresh(config)

    return {
        "code": 0,
        "message": "配置已更新",
        "data": {
            "fixed_teachers_per_room": config.fixed_teachers_per_room,
            "patrol_teacher_count_per_slot_pair": config.patrol_teacher_count_per_slot_pair,
            "patrol_group_rules": req.patrol_group_rules,
            "classroom_priority_rules": req.classroom_priority_rules,
            "enable_max_days_constraint": config.enable_max_days_constraint,
            "enable_day_continuity_constraint": config.enable_day_continuity_constraint,
            "max_days": config.max_days,
            "exam_start_date": config.exam_start_date.isoformat() if config.exam_start_date else None,
            "exam_weeks": config.exam_weeks,
            "ab_major_preference": config.ab_major_preference,
            "ab_major_tolerance": config.ab_major_tolerance,
        },
    }
