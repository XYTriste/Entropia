"""构造真实的生成、排考和首次发布流程，供两套调剂路由共用。"""

from sqlalchemy import select

from app.models import (
    Class,
    Classroom,
    Course,
    CourseClass,
    Exam,
    ExamClassroom,
    ExamClassroomClass,
    ExamPeriod,
    ExamTeacher,
    Major,
    PatrolTeacher,
    ScheduleVersion,
    Teacher,
    TimeSlot,
)
from app.models.classroom import ClassroomType
from app.models.teacher import TeacherType


def data(response):
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["code"] == 0
    return payload["data"]


async def snapshot(client, version_id):
    version = data(await client.get(f"/api/scheduler/versions/{version_id}"))
    assert version["snapshot"]["validation"]["valid"] is True
    return version["snapshot"]


async def publish(client, db, *, parallel=False, limit=1, teacher_count=14):
    """默认同一班两门课连续考试。limit=1 时两个固定岗团队必定互不相同。"""
    major = Major(name="测试专业")
    db.add(major)
    await db.flush()
    groups = [
        Class(name=f"测试班{i}", grade=1, major_id=major.id, student_count=25) for i in range(2)
    ]
    courses = [Course(name=f"测试课程{i}") for i in range(2)]
    db.add_all(groups + courses)
    await db.flush()
    for index, course in enumerate(courses):
        db.add(
            CourseClass(course_id=course.id, class_id=groups[index if parallel else 0].id, grade=1)
        )
    for index, size in enumerate([50, 60, 70, 10, 80]):
        db.add(
            Classroom(
                name=f"教室{size}",
                capacity=size,
                room_type=ClassroomType.REGULAR,
                is_active=index != 4,
                building="测试楼",
                floor=1,
            )
        )
    for index in range(teacher_count):
        db.add(
            Teacher(
                name=f"教师{index:02d}",
                max_slots=limit,
                teacher_type=TeacherType.FULL_TIME if index < 8 else TeacherType.PART_TIME,
            )
        )
    await db.commit()
    generated = data(
        await client.post("/api/time-slots/generate", json={"start_date": "2026-06-01", "weeks": 1})
    )
    assert generated["total"] == 20
    job = data(await client.post("/api/scheduler/run", json={}))
    assert job["status"] == "completed", job
    version_id = job["result"]["version_id"]
    active = data(
        await client.post(
            f"/api/scheduler/apply/{version_id}",
            json={"expected_revision": 0, "reason": "期末排考发布"},
        )
    )
    assert active["revision"] == 1
    plan = await snapshot(client, active["version_id"])
    assert len(plan["exams"]) == 2
    a, b = plan["exams"]
    assert (a["time_slot_id"] == b["time_slot_id"]) is parallel
    return plan


def team(exam, role="fixed"):
    return [t["teacher_id"] for t in exam["teachers"] if t["role"] == role]


async def substitute(db, *, part_time=False):
    query = select(Teacher.id).where(Teacher.current_slots == 0, Teacher.is_active)
    if part_time:
        query = query.where(Teacher.teacher_type == TeacherType.PART_TIME)
    teacher = await db.scalar(query.order_by(Teacher.id))
    assert teacher is not None
    return teacher


async def edit(client, path, revision=1, **fields):
    response = await client.post(
        f"/api/{path}", json={"expected_revision": revision, "reason": "紧急调班", **fields}
    )
    result = data(response)
    assert result["success"] is True
    assert result["revision"] == revision + 1
    if "undo" not in path:
        assert result["version_id"] == result["operation_id"]
    return result


async def projection(db):
    models = (
        ExamPeriod,
        ScheduleVersion,
        Exam,
        ExamClassroom,
        ExamClassroomClass,
        ExamTeacher,
        PatrolTeacher,
        Teacher,
    )
    return {
        model.__tablename__: (await db.execute(select(model.__table__).order_by(model.id))).all()
        for model in models
    }


async def rejected(client, db, path, *, status=409, revision=1, **fields):
    before = await projection(db)
    response = await client.post(
        f"/api/{path}", json={"expected_revision": revision, "reason": "紧急调班", **fields}
    )
    assert response.status_code == status, response.text
    assert before == await projection(db)
    return response.json()["detail"]


async def slot(db, code):
    return await db.scalar(
        select(TimeSlot.id).where(
            TimeSlot.exam_date.is_not(None), TimeSlot.day_of_week == 1, TimeSlot.slot_code == code
        )
    )


async def loads(db):
    return dict((await db.execute(select(Teacher.id, Teacher.current_slots))).all())
