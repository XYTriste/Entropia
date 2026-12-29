"""
考试排考系统 - API 接口测试

覆盖主要 HTTP API 端点：
- 教师 API (CRUD、搜索、启用/禁用、负荷统计)
- 教室 API (CRUD、启用/禁用)
- 课程 API (CRUD、班级关联、AB 卷标记)
- 学生 API (CRUD、按班级过滤)
- 班级 API (CRUD、关联专业)
- 时段 API (列表、总览矩阵)
- 排考 API (触发排考、状态查询、版本管理、回滚)
- 排考结果 API (总览矩阵、教师甘特图、教室矩阵、班级视图、课程视图)
- 教师调剂 API (转移、批量转交，微调与撤销见 test_adjustment.py)
- 审计日志 API (列表、过滤)
- 健康检查 API
- 错误处理测试 (404、400、422)
"""

import json

import pytest
from sqlalchemy import select

from app.models import CourseClass, Exam, ExamClassroomClass, ExamTeacher
from app.models.exam import ExamStatus
from app.models.schedule_version import ScheduleVersionStatus
from tests.factories import ScheduleVersionFactory


def response_data(response):
    """统一校验 HTTP 状态与 API 信封后，返回业务数据。"""
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == 0
    return body["data"]


# ============================================================
# 教师 API 测试
# ============================================================


class TestTeacherAPI:
    """教师 API 测试"""

    async def test_list_teachers(self, client, sample_teachers):
        """测试获取教师列表"""
        resp = await client.get("/api/teachers/")
        data = response_data(resp)
        assert data["total"] == 50
        assert len(data["items"]) == 50

    async def test_list_teachers_pagination(self, client, sample_teachers):
        """测试教师列表分页"""
        resp = await client.get("/api/teachers/?skip=0&limit=10")
        data = response_data(resp)
        assert data["total"] == 50
        assert len(data["items"]) == 10

    async def test_list_teachers_skip(self, client, sample_teachers):
        """测试教师列表跳过"""
        resp = await client.get("/api/teachers/?skip=45")
        data = response_data(resp)
        assert len(data["items"]) == 5

    async def test_search_teacher_by_name(self, client, sample_teachers):
        """测试按名称搜索教师"""
        resp = await client.get("/api/teachers/?search=教师001")
        data = response_data(resp)
        assert len(data["items"]) == 1
        assert data["items"][0]["name"] == "教师001"

    async def test_search_teacher_by_type(self, client, sample_teachers):
        """测试按类型过滤教师"""
        resp = await client.get("/api/teachers/?teacher_type=full_time")
        data = response_data(resp)
        assert len(data["items"]) == 35
        for t in data["items"]:
            assert t["teacher_type"] == "full_time"

    async def test_search_teacher_part_time(self, client, sample_teachers):
        """测试按兼职类型过滤"""
        resp = await client.get("/api/teachers/?teacher_type=part_time")
        data = response_data(resp)
        assert len(data["items"]) == 15

    async def test_search_teacher_combined(self, client, sample_teachers):
        """测试组合条件搜索"""
        resp = await client.get("/api/teachers/?teacher_type=full_time&search=教师001")
        data = response_data(resp)
        assert len(data["items"]) == 1
        assert data["items"][0]["teacher_type"] == "full_time"

    async def test_create_teacher(self, client):
        """测试创建教师"""
        resp = await client.post(
            "/api/teachers/",
            json={
                "name": "新教师",
                "teacher_type": "full_time",
                "max_slots": 5,
            },
        )
        data = response_data(resp)
        assert data["name"] == "新教师"
        assert data["teacher_type"] == "full_time"

    async def test_create_teacher_invalid_type(self, client):
        """测试创建教师时使用无效类型"""
        resp = await client.post(
            "/api/teachers/",
            json={
                "name": "无效教师",
                "teacher_type": "invalid_type",
                "max_slots": 5,
            },
        )
        assert resp.status_code == 422

    async def test_negative_max_slots(self, client):
        """教师场次上限由 API 约束为非负数。"""
        resp = await client.post(
            "/api/teachers/", json={"name": "无效", "max_slots": -1}
        )
        assert resp.status_code == 422
        assert resp.json()["detail"][0]["loc"][-1] == "max_slots"

    async def test_create_teacher_missing_name(self, client):
        """测试创建教师缺少名称"""
        resp = await client.post(
            "/api/teachers/",
            json={
                "teacher_type": "full_time",
                "max_slots": 5,
            },
        )
        assert resp.status_code == 422

    async def test_get_teacher(self, client, sample_teachers):
        """测试获取单个教师"""
        teacher = sample_teachers[0]
        resp = await client.get(f"/api/teachers/{teacher.id}")
        data = response_data(resp)
        assert data["id"] == teacher.id
        assert data["name"] == teacher.name

    async def test_get_teacher_not_found(self, client):
        """测试获取不存在的教师"""
        resp = await client.get("/api/teachers/99999")
        assert resp.status_code == 404

    async def test_update_teacher(self, client, sample_teachers):
        """测试更新教师"""
        teacher = sample_teachers[0]
        resp = await client.put(
            f"/api/teachers/{teacher.id}",
            json={
                "name": "修改后",
                "teacher_type": "full_time",
                "max_slots": 6,
            },
        )
        data = response_data(resp)
        assert data["name"] == "修改后"

    async def test_update_teacher_not_found(self, client):
        """测试更新不存在的教师"""
        resp = await client.put(
            "/api/teachers/99999",
            json={
                "name": "不存在",
                "teacher_type": "full_time",
            },
        )
        assert resp.status_code == 404

    async def test_delete_teacher(self, client, sample_teachers):
        """测试删除教师"""
        teacher = sample_teachers[-1]
        resp = await client.delete(f"/api/teachers/{teacher.id}")
        assert resp.status_code == 200

        resp2 = await client.get(f"/api/teachers/{teacher.id}")
        assert resp2.status_code == 404

    async def test_delete_teacher_not_found(self, client):
        """测试删除不存在的教师"""
        resp = await client.delete("/api/teachers/99999")
        assert resp.status_code == 404

    async def test_toggle_teacher(self, client, sample_teachers):
        """测试切换教师启用/禁用状态"""
        teacher = sample_teachers[0]
        original = teacher.is_active
        resp = await client.patch(f"/api/teachers/{teacher.id}/toggle-active")
        data = response_data(resp)
        assert data["is_active"] is not original

    async def test_teacher_load_stats(self, client, sample_teachers):
        """测试教师负荷统计"""
        resp = await client.get("/api/teachers/workload/stats")
        data = response_data(resp)
        assert data["full_time"]["count"] == 35
        assert data["part_time"]["count"] == 15
        assert data["part_time"]["total_slots"] == 45
        assert data["full_time"]["used_slots"] == 0
        assert data["overload_teachers"] == []


# ============================================================
# 教室 API 测试
# ============================================================


class TestClassroomAPI:
    """教室 API 测试"""

    async def test_list_classrooms(self, client, sample_classrooms):
        """测试获取教室列表"""
        resp = await client.get("/api/classrooms/")
        data = response_data(resp)
        assert len(data["items"]) == 15

    async def test_create_classroom(self, client):
        """测试创建教室"""
        resp = await client.post(
            "/api/classrooms/",
            json={
                "name": "A-301",
                "capacity": 100,
                "room_type": "regular",
                "building": "A楼",
                "floor": 3,
            },
        )
        data = response_data(resp)
        assert data["name"] == "A-301"
        assert data["capacity"] == 100

    async def test_get_classroom(self, client, sample_classrooms):
        """测试获取单个教室"""
        room = sample_classrooms[0]
        resp = await client.get(f"/api/classrooms/{room.id}")
        data = response_data(resp)
        assert data["id"] == room.id

    async def test_update_classroom(self, client, sample_classrooms):
        """测试更新教室"""
        room = sample_classrooms[0]
        resp = await client.put(
            f"/api/classrooms/{room.id}",
            json={
                "name": room.name,
                "capacity": 150,
                "room_type": "regular",
            },
        )
        data = response_data(resp)
        assert data["capacity"] == 150

    async def test_toggle_classroom(self, client, sample_classrooms):
        """测试切换教室启用/禁用"""
        room = sample_classrooms[0]
        resp = await client.patch(f"/api/classrooms/{room.id}/toggle-active")
        data = response_data(resp)
        assert data["is_active"] is False

    async def test_create_classroom_invalid_capacity(self, client):
        """测试创建容量为零的教室"""
        resp = await client.post(
            "/api/classrooms/",
            json={
                "name": "无效教室",
                "capacity": 0,
                "room_type": "regular",
            },
        )
        assert resp.status_code == 422


# ============================================================
# 课程 API 测试
# ============================================================


class TestCourseAPI:
    """课程 API 测试"""

    async def test_list_courses(self, client, sample_courses):
        """测试获取课程列表"""
        resp = await client.get("/api/courses/")
        data = response_data(resp)
        assert len(data["items"]) == 12

    async def test_create_course(self, client):
        """测试创建课程"""
        resp = await client.post(
            "/api/courses/",
            json={
                "name": "新课程",
                "course_type": "major",
                "needs_ab": False,
            },
        )
        data = response_data(resp)
        assert data["name"] == "新课程"

    async def test_create_course_public(self, client, sample_time_slots):
        """测试创建公共课"""
        resp = await client.post(
            "/api/courses/",
            json={
                "name": "公共新课",
                "dept_assigned_date": 1,
                "dept_assigned_time_slot_id": sample_time_slots[0].id,
                "course_type": "public",
                "needs_ab": False,
            },
        )
        data = response_data(resp)
        assert data["course_type"] == "public"
        assert data["dept_assigned_time_slot_id"] == sample_time_slots[0].id

    async def test_create_course_ab_needed(self, client):
        """测试创建需要 AB 卷的课程"""
        resp = await client.post(
            "/api/courses/",
            json={
                "name": "AB卷课程",
                "course_type": "major",
                "needs_ab": True,
            },
        )
        data = response_data(resp)
        assert data["needs_ab"] is True

    async def test_get_course(self, client, sample_courses):
        """测试获取单个课程"""
        course = sample_courses[0]
        resp = await client.get(f"/api/courses/{course.id}")
        data = response_data(resp)
        assert data["id"] == course.id

    async def test_update_course(self, client, sample_courses):
        """测试更新课程"""
        course = sample_courses[0]
        resp = await client.put(
            f"/api/courses/{course.id}",
            json={
                "name": "修改课程名",
                "course_type": "major",
                "needs_ab": True,
            },
        )
        data = response_data(resp)
        assert data["name"] == "修改课程名"

    async def test_delete_course(self, client, sample_courses):
        """测试删除课程"""
        course = sample_courses[-1]
        resp = await client.delete(f"/api/courses/{course.id}")
        assert resp.status_code == 200

        resp2 = await client.get(f"/api/courses/{course.id}")
        assert resp2.status_code == 404

    async def test_create_course_with_classes(self, client, sample_classes):
        """测试创建课程并关联班级"""
        resp = await client.post(
            "/api/courses/",
            json={
                "name": "带班级课程",
                "course_type": "major",
                "needs_ab": False,
                "class_ids": [
                    {"class_id": c.id, "grade": c.grade} for c in sample_classes[:2]
                ],
            },
        )
        data = response_data(resp)
        assert data["name"] == "带班级课程"
        links = response_data(await client.get(f"/api/courses/{data['id']}/classes"))
        assert {link["class_id"] for link in links["classes"]} == {
            c.id for c in sample_classes[:2]
        }


# ============================================================
# 学生 API 测试
# ============================================================


class TestStudentAPI:
    """学生 API 测试"""

    async def test_list_students(self, client, sample_students):
        """测试获取学生列表"""
        resp = await client.get("/api/students/?all=true")
        data = response_data(resp)
        assert len(data["items"]) == 1000

    async def test_list_students_pagination(self, client, sample_students):
        """测试学生列表分页"""
        resp = await client.get("/api/students/?skip=0&limit=20")
        data = response_data(resp)
        assert data["total"] == 1000
        assert len(data["items"]) == 20

    async def test_create_student(self, client, sample_classes):
        """测试创建学生"""
        resp = await client.post(
            "/api/students/",
            json={
                "student_no": "2023999999",
                "name": "新学生",
                "class_id": sample_classes[0].id,
            },
        )
        data = response_data(resp)
        assert data["student_no"] == "2023999999"

    async def test_create_student_duplicate_no(self, client, sample_students):
        """测试创建重复学号的学生"""
        existing = sample_students[0]
        resp = await client.post(
            "/api/students/",
            json={
                "student_no": existing.student_no,
                "name": "重复学生",
                "class_id": existing.class_id,
            },
        )
        assert resp.status_code == 400

    async def test_filter_students_by_class(
        self, client, sample_students, sample_classes
    ):
        """测试按班级过滤学生"""
        cls = sample_classes[0]
        resp = await client.get(f"/api/students/?class_id={cls.id}")
        data = response_data(resp)
        assert len(data["items"]) == 25
        assert all(s["class_id"] == cls.id for s in data["items"])


# ============================================================
# 班级 API 测试
# ============================================================


class TestClassAPI:
    """班级 API 测试"""

    async def test_list_classes(self, client, sample_classes):
        """测试获取班级列表"""
        resp = await client.get("/api/classes/")
        data = response_data(resp)
        assert len(data["items"]) == 40

    async def test_create_class(self, client, sample_majors):
        """测试创建班级"""
        resp = await client.post(
            "/api/classes/",
            json={
                "name": "新班级",
                "major_id": sample_majors[0].id,
                "grade": 1,
                "student_count": 30,
            },
        )
        data = response_data(resp)
        assert data["name"] == "新班级"

    async def test_create_class_duplicate(self, client, sample_classes):
        """测试创建重复班级"""
        cls = sample_classes[0]
        resp = await client.post(
            "/api/classes/",
            json={
                "name": cls.name,
                "major_id": cls.major_id,
                "grade": cls.grade,
                "student_count": 30,
            },
        )
        assert resp.status_code == 400

    async def test_get_class(self, client, sample_classes):
        """测试获取单个班级"""
        cls = sample_classes[0]
        resp = await client.get(f"/api/classes/{cls.id}")
        data = response_data(resp)
        assert data["id"] == cls.id

    async def test_delete_class(self, client, sample_classes):
        """测试删除班级"""
        cls = sample_classes[-1]
        resp = await client.delete(f"/api/classes/{cls.id}")
        assert resp.status_code == 200


# ============================================================
# 时段 API 测试
# ============================================================


class TestTimeSlotAPI:
    """时段 API 测试"""

    async def test_list_time_slots(self, client, sample_time_slots):
        """测试获取时段列表"""
        resp = await client.get("/api/time-slots/")
        data = response_data(resp)
        assert len(data["items"]) == 20

    async def test_time_slot_fields(self, client, sample_time_slots):
        """测试时段字段完整性"""
        resp = await client.get("/api/time-slots/")
        data = response_data(resp)
        first = data["items"][0]
        assert "day_of_week" in first
        assert "slot_code" in first
        assert "start_time" in first
        assert "end_time" in first
        assert "is_continuous" in first


# ============================================================
# 排考 API 测试
# ============================================================


class TestSchedulerAPI:
    """确认真实任务、版本和结果表的转换，不把 HTTP 成功当成排考成功。"""

    @pytest.fixture
    async def draft(
        self,
        client,
        db_session,
        sample_courses,
        sample_classes,
        sample_teachers,
        sample_classrooms,
    ):
        course, group = sample_courses[3], sample_classes[0]
        db_session.add(
            CourseClass(course_id=course.id, class_id=group.id, grade=group.grade)
        )
        await db_session.flush()
        generated = response_data(
            await client.post(
                "/api/time-slots/generate",
                json={"start_date": "2026-06-01", "weeks": 1},
            )
        )
        assert generated["total"] == 20
        job = response_data(
            await client.post("/api/scheduler/run", json={"course_ids": [course.id]})
        )
        assert job["status"] == "completed", job
        assert job["result"]["success"] is True
        assert job["result"]["exams_scheduled"] == 1
        return job

    async def test_trigger_schedule(self, client, draft, sample_courses):
        version_id = draft["result"]["version_id"]
        data = response_data(await client.get(f"/api/scheduler/versions/{version_id}"))
        assert data["status"] == "draft"
        (exam,) = data["snapshot"]["exams"]
        assert exam["course_id"] == sample_courses[3].id
        assert exam["exam_date"] == "2026-06-01"
        assert response_data(await client.get("/api/exams/"))["total"] == 0

    async def test_get_schedule_status(self, client, draft):
        job = response_data(
            await client.get(f"/api/scheduler/status/{draft['job_id']}")
        )
        assert job == draft

    async def test_unknown_job(self, client):
        assert (await client.get("/api/scheduler/status/missing")).status_code == 404

    async def test_templates_alone_cannot_start(
        self, client, sample_courses, sample_classrooms
    ):
        job = response_data(await client.post("/api/scheduler/run", json={}))
        assert job["status"] == "failed"
        assert "时段" in job["error"]

    async def test_list_schedule_versions(self, client, sample_schedule_version):
        data = response_data(await client.get("/api/scheduler/versions"))
        assert data["total"] == 1
        assert data["items"][0]["id"] == sample_schedule_version.id
        assert data["items"][0]["status"] == "draft"

    async def test_publish_version(self, client, draft, sample_courses):
        version_id = draft["result"]["version_id"]
        data = response_data(await client.post(f"/api/scheduler/apply/{version_id}"))
        assert data["version_id"] == version_id
        exams = response_data(await client.get("/api/exams/"))
        assert exams["total"] == 1
        exam = exams["items"][0]
        assert exam["course_id"] == sample_courses[3].id
        assert len(exam["fixed_teachers"]) == 2

    async def test_archive_version(
        self, client, db_session, draft, sample_schedule_version
    ):
        """发布新版本会归档此前的发布版本。"""
        sample_schedule_version.status = ScheduleVersionStatus.PUBLISHED
        await db_session.flush()
        response_data(
            await client.post(f"/api/scheduler/apply/{draft['result']['version_id']}")
        )
        versions = response_data(await client.get("/api/scheduler/versions"))
        statuses = {v["id"]: v["status"] for v in versions["items"]}
        assert statuses == {
            sample_schedule_version.id: "archived",
            draft["result"]["version_id"]: "published",
        }

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="回滚只更新版本标记，未将历史明细恢复到现行考表",
    )
    async def test_rollback_version(self, client, db_session, draft, sample_courses):
        first_id = draft["result"]["version_id"]
        response_data(await client.post(f"/api/scheduler/apply/{first_id}"))
        first = response_data(await client.get(f"/api/scheduler/versions/{first_id}"))
        snapshot = first["snapshot"]
        snapshot["exams"][0]["course_id"] = sample_courses[4].id
        snapshot["exams"][0]["course_name"] = sample_courses[4].name
        other = ScheduleVersionFactory(data_snapshot=json.dumps(snapshot))
        db_session.add(other)
        await db_session.flush()
        response_data(await client.post(f"/api/scheduler/apply/{other.id}"))
        assert (
            response_data(await client.get("/api/exams/"))["items"][0]["course_id"]
            == sample_courses[4].id
        )
        response_data(await client.post(f"/api/scheduler/rollback/{first_id}"))
        restored = response_data(await client.get("/api/exams/"))
        (restored_exam,) = restored["items"]
        if restored_exam["course_id"] == sample_courses[4].id:
            pytest.fail("回滚成功后仍显示第二版课程")
        assert restored_exam["course_id"] == sample_courses[3].id

    async def test_missing_version(self, client):
        assert (await client.post("/api/scheduler/apply/99999")).status_code == 404
        assert (await client.post("/api/scheduler/rollback/99999")).status_code == 404


class TestExamResultAPI:
    """已发布数据的只读查询。考试由排考版本发布生成，调整通过专用接口完成。"""

    async def test_overview_matrix(self, client, sample_exam):
        matrix = response_data(await client.get("/api/exams/overview/matrix"))["matrix"]
        events = [e for day in matrix.values() for e in day["T1"]]
        assert [e["exam_id"] for e in events] == [sample_exam.id]

    async def test_teacher_gantt(self, client, sample_exam):
        teachers = response_data(await client.get("/api/exams/teachers/gantt"))[
            "teachers"
        ]
        fixed = [e for t in teachers for e in t["events"] if e["role"] == "fixed"]
        assert [e["exam_id"] for e in fixed] == [sample_exam.id] * 2

    async def test_classroom_matrix(self, client, sample_exam, sample_classrooms):
        matrix = response_data(await client.get("/api/exams/classrooms/matrix"))[
            "matrix"
        ]
        events = [
            e for exams in matrix[sample_classrooms[0].name].values() for e in exams
        ]
        assert [e["exam_id"] for e in events] == [sample_exam.id]

    async def test_class_view(
        self,
        client,
        db_session,
        sample_classes,
        sample_exam,
        sample_classrooms,
        sample_teachers,
    ):
        cls = sample_classes[0]
        assignment = sample_exam.classroom_assignments[0]
        db_session.add(
            ExamClassroomClass(
                exam_classroom_id=assignment.id,
                class_id=cls.id,
                student_count=cls.student_count,
            )
        )
        await db_session.flush()
        data = response_data(await client.get(f"/api/exams/classes/{cls.id}/schedule"))
        (event,) = data["exams"]
        assert event["exam_id"] == sample_exam.id
        assert event["classroom_name"] == sample_classrooms[0].name
        assert set(event["teacher_names"]) == {t.name for t in sample_teachers[:2]}

    async def test_class_view_without_assignment(self, client, sample_classes):
        cls = sample_classes[0]
        data = response_data(await client.get(f"/api/exams/classes/{cls.id}/schedule"))
        assert data["class_name"] == cls.name
        assert data["exams"] == []

    async def test_course_view(self, client, sample_exam):
        data = response_data(
            await client.get(f"/api/exams/courses/{sample_exam.course_id}/detail")
        )
        assert [exam["id"] for exam in data["exams"]] == [sample_exam.id]

    async def test_list_exams(self, client, sample_exam):
        data = response_data(await client.get("/api/exams/"))
        assert data["total"] == 1
        assert data["items"][0]["status"] == "scheduled"

    async def test_get_exam(self, client, sample_exam):
        data = response_data(await client.get(f"/api/exams/{sample_exam.id}"))
        assert data["course_id"] == sample_exam.course_id
        assert data["time_slot"]["id"] == sample_exam.time_slot_id

    @pytest.mark.parametrize(
        "path", ["99999", "courses/99999/detail", "classes/99999/schedule"]
    )
    async def test_missing_resource(self, client, path):
        assert (await client.get(f"/api/exams/{path}")).status_code == 404

    async def test_invalid_time_slot_filter(self, client, sample_exam):
        data = response_data(await client.get("/api/exams/?time_slot_id=99999"))
        assert data["items"] == []


class TestTeacherTransferAPI:
    """React 调剂页面使用的独立 /transfer 路径。"""

    async def test_swap_exams(
        self,
        client,
        db_session,
        sample_exam,
        sample_courses,
        sample_time_slots,
        sample_classrooms,
        sample_teachers,
    ):
        teacher_a, teacher_b = sample_teachers[0], sample_teachers[2]
        second = Exam(
            course_id=sample_courses[3].id,
            time_slot_id=sample_time_slots[1].id,
            status=ExamStatus.SCHEDULED,
            teacher_assignments=[
                ExamTeacher(
                    teacher_id=teacher_b.id, classroom_id=sample_classrooms[1].id
                )
            ],
        )
        db_session.add(second)
        teacher_b.current_slots = 1
        await db_session.flush()
        result = response_data(
            await client.post(
                "/api/transfer/swap",
                json={
                    "teacher_a_id": teacher_a.id,
                    "teacher_b_id": teacher_b.id,
                    "exam_a_id": sample_exam.id,
                    "exam_b_id": second.id,
                    "reason": "调班",
                },
            )
        )
        assert result["success"] is True
        assignments = await db_session.execute(
            select(ExamTeacher.teacher_id, ExamTeacher.exam_id)
        )
        assert set(assignments) == {
            (teacher_b.id, sample_exam.id),
            (sample_teachers[1].id, sample_exam.id),
            (teacher_a.id, second.id),
        }

    @pytest.mark.parametrize("path", ["transfer", "batch"])
    async def test_transfer(
        self, client, path, db_session, sample_exam, sample_teachers
    ):
        source_id = await db_session.scalar(
            select(ExamTeacher.teacher_id).where(ExamTeacher.exam_id == sample_exam.id)
        )
        target = next(t for t in sample_teachers if t.current_slots == 0)
        payload = {
            "from_teacher_id": source_id,
            "to_teacher_id": target.id,
            "reason": "补位",
        }
        if path == "transfer":
            payload["exam_id"] = sample_exam.id
        else:
            payload["exam_ids"] = [sample_exam.id]
        result = response_data(await client.post(f"/api/transfer/{path}", json=payload))
        assert result["success"] is True
        assert result["operation_id"]
        if path == "batch":
            assert result["transferred_count"] == 1
        assigned = set(
            await db_session.scalars(
                select(ExamTeacher.teacher_id).where(
                    ExamTeacher.exam_id == sample_exam.id
                )
            )
        )
        assert target.id in assigned
        assert source_id not in assigned
        await db_session.refresh(target)
        assert target.current_slots == 1

    @pytest.mark.parametrize("path", ["transfer", "batch", "swap"])
    async def test_missing_ids(self, client, path):
        resp = await client.post(f"/api/transfer/{path}", json={})
        assert resp.status_code == 400
        assert "参数" in resp.json()["detail"]


class TestAuditLogAPI:
    """审计日志列表、过滤和分页。"""

    async def test_list_audit_logs(self, client, sample_audit_log):
        data = response_data(await client.get("/api/audit-logs/"))
        assert data["total"] == 1
        assert data["items"][0]["id"] == sample_audit_log.id

    async def test_list_audit_logs_pagination(self, client, sample_audit_log):
        data = response_data(await client.get("/api/audit-logs/?skip=1&limit=10"))
        assert data["total"] == 1
        assert data["items"] == []

    @pytest.mark.parametrize(
        "field,value", [("action", "create"), ("entity_type", "exam")]
    )
    async def test_filter_audit_logs(self, client, sample_audit_log, field, value):
        match = response_data(
            await client.get("/api/audit-logs/", params={field: value})
        )
        assert [item["id"] for item in match["items"]] == [sample_audit_log.id]
        other = response_data(
            await client.get("/api/audit-logs/", params={field: "other"})
        )
        assert other["total"] == 0


class TestHealthAPI:
    async def test_health_check(self, client):
        response = await client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    async def test_health_response_structure(self, client):
        data = (await client.get("/api/health")).json()
        assert data["app"]
        assert data["version"]


class TestErrorHandling:
    async def test_404_not_found(self, client):
        assert (await client.get("/api/nonexistent")).status_code == 404

    @pytest.mark.parametrize(
        "url", ["/api/teachers/", "/api/classrooms/", "/api/adjustments/move-exam-time"]
    )
    async def test_missing_required_fields(self, client, url):
        response = await client.post(url, json={})
        assert response.status_code == 422
        assert response.json()["detail"][0]["type"] == "missing"

    async def test_grade_out_of_range(self, client, sample_majors):
        resp = await client.post(
            "/api/classes/",
            json={
                "name": "未知年级",
                "major_id": sample_majors[0].id,
                "grade": 5,
            },
        )
        assert resp.status_code == 422
        assert resp.json()["detail"][0]["loc"][-1] == "grade"

    async def test_invalid_method(self, client):
        assert (await client.post("/api/exams/", json={})).status_code == 405
