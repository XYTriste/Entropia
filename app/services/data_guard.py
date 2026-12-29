"""在写入前保护当前考表和未建立外键的版本快照。"""

from collections.abc import Sequence

from fastapi import HTTPException
from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Base,
    Class,
    Classroom,
    Course,
    CourseClass,
    Exam,
    Major,
    PatrolTeacher,
    ScheduleVersion,
    Student,
    Teacher,
    TimeSlot,
)
from app.models.schedule_version import ScheduleVersionStatus

# 清空仅涉及这七张基础表，按外键依赖顺序删除。
BASE_MODELS = (CourseClass, Student, Class, Course, Major, Teacher, Classroom)


async def lock_schedule_inputs(db: AsyncSession, *, exclusive: bool = False) -> None:
    """普通资料编辑共享锁，时段和删除操作互斥，事务结束时自动释放。"""
    if db.get_bind().dialect.name == "postgresql":
        # 保护空表上的首次生成和版本引用检查。普通查询不受影响。
        mode = "SHARE ROW EXCLUSIVE" if exclusive else "SHARE"
        await db.execute(
            text(f"LOCK TABLE time_slots, schedule_versions, exams, patrol_teachers IN {mode} MODE")
        )


async def has_active_schedule(db: AsyncSession, *, include_history: bool = False) -> bool:
    """检查现行考表。删除前还须检查草稿、归档版本等只保留 JSON 引用的记录。"""
    versions = select(ScheduleVersion.id)
    if not include_history:
        versions = versions.where(ScheduleVersion.status == ScheduleVersionStatus.PUBLISHED)
    protected = or_(
        select(Exam.id).exists(),
        select(PatrolTeacher.id).exists(),
        versions.exists(),
    )
    return bool(await db.scalar(select(protected)))


async def guard_no_schedule(db: AsyncSession) -> None:
    """各批次共用的基础资料和模板须保留所有历史版本的引用。"""
    if await has_active_schedule(db, include_history=True):
        raise HTTPException(
            status_code=409,
            detail="已有考试、巡考或排考版本，无法删除基础资料或更改考试时段。",
        )


async def guard_template_change(db: AsyncSession) -> None:
    """网页初始化和 Excel 模板导入只在准备考试日历前开放。"""
    await lock_schedule_inputs(db, exclusive=True)
    await guard_no_schedule(db)
    dated = select(TimeSlot.id).where(TimeSlot.exam_date.is_not(None))
    if await db.scalar(select(dated.exists())):
        raise HTTPException(status_code=409, detail="已生成日期时段，不能重置或导入模板。")


async def guard_delete(
    db: AsyncSession, model: type[Base] | None = None, ids: Sequence[int] = ()
) -> None:
    """单项删除、批量删除和清空共用同一检查。model 为空表示清空基础数据。"""
    if model is not None and model not in BASE_MODELS and model is not TimeSlot:
        return
    await lock_schedule_inputs(db, exclusive=True)
    if model is not None:
        if not ids:
            raise HTTPException(status_code=400, detail="请选择要删除的记录。")
        # 在检查引用之前锁定目标，避免检查通过后有新的外键指向这些行。
        await db.execute(
            select(model.id).where(model.id.in_(ids)).order_by(model.id).with_for_update()
        )
    await guard_no_schedule(db)
    if model is TimeSlot:
        templates = select(TimeSlot.id).where(TimeSlot.id.in_(ids), TimeSlot.exam_date.is_(None))
        if await db.scalar(select(templates.exists())):
            raise HTTPException(status_code=409, detail="时段模板不可删除。")
        courses = select(Course.id).where(Course.dept_assigned_time_slot_id.in_(ids))
        if await db.scalar(select(courses.exists())):
            raise HTTPException(status_code=409, detail="已有课程指定该时段，不能删除。")
        dated = select(TimeSlot.id).where(TimeSlot.id.in_(ids), TimeSlot.exam_date.is_not(None))
        if await db.scalar(select(dated.exists())):
            raise HTTPException(status_code=409, detail="日期时段由考试批次管理，旧日历只读，不能单独删除。")
    elif model is Teacher or model is None:
        assigned = select(Teacher.id).where(Teacher.current_slots > 0)
        if model is Teacher:
            assigned = assigned.where(Teacher.id.in_(ids))
        if await db.scalar(select(assigned.exists())):
            raise HTTPException(status_code=409, detail="教师仍有监考场次，不能删除。")
    elif model is Class:
        students = select(Student.id).where(Student.class_id.in_(ids))
        if await db.scalar(select(students.exists())):
            raise HTTPException(status_code=409, detail="班级下还有学生，不能删除。")
    elif model is Major:
        classes = select(Class.id).where(Class.major_id.in_(ids))
        if await db.scalar(select(classes.exists())):
            raise HTTPException(status_code=409, detail="专业下还有班级，不能删除。")
