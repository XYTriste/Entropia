"""结果视图的公开字段。历史记录只提供原版本中可读的时间、班级与教师信息。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class _View(BaseModel):
    # 增加返回字段时须同步模型和 OpenAPI，避免序列化时静默丢弃。
    model_config = ConfigDict(extra="forbid")


class ExamDate(_View):
    day_of_week: int | None
    day_name: str
    exam_date: str | None
    date_label: str | None


class ExamEvent(ExamDate):
    exam_id: int | None
    course_id: int
    course_name: str
    course_type: str
    exam_label: str | None
    is_locked: bool
    time_slot_id: int | None
    slot_code: str | None
    time_range: str


class ExamSlot(ExamDate):
    id: int | None
    period_id: int | None
    slot_code: str | None
    start_time: str | None
    end_time: str | None
    time_range: str


class RoomClass(_View):
    class_id: int
    class_name: str
    student_count: int


class ExamRoom(_View):
    classroom_id: int
    classroom_name: str
    capacity: int
    total_students: int
    classes: list[RoomClass]


class TeacherInfo(_View):
    teacher_id: int
    teacher_name: str
    teacher_type: str | None
    max_slots: int | None


class ExamPost(TeacherInfo):
    role: str
    classroom_id: int | None
    classroom_name: str | None
    patrol_group_name: str | None


class OverviewExam(ExamEvent):
    classrooms: list[ExamRoom]
    teachers: list[ExamPost]
    total_students: int


class ExamDetail(OverviewExam):
    """未排考的记录可缺时段，历史快照不补造现行表时间戳。"""

    id: int | None
    period_id: int | None
    start_time: str | None
    end_time: str | None
    status: str
    time_slot: ExamSlot
    fixed_teachers: list[ExamPost]
    patrol_teachers: list[ExamPost]
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ExamList(_View):
    total: int
    items: list[ExamDetail]
    skip: int
    limit: int


class OverviewMatrixResponse(_View):
    """外层按实际日期或星期分组，内层以节次编码为键。"""

    matrix: dict[str, dict[str, list[OverviewExam]]]


class ClassroomEvent(ExamEvent):
    total_students: int
    class_names: list[str]
    teacher_names: list[str]


class ClassroomMatrixResponse(_View):
    """外层按教室名分组，内层以日期和节次为键。"""

    matrix: dict[str, dict[str, list[ClassroomEvent]]]


class PatrolEvent(ExamDate, ExamPost):
    """巡考按实际节次展示，同一教师在同节只显示一次。"""


class PatrolMatrixResponse(_View):
    matrix: dict[str, dict[str, list[PatrolEvent]]]
    group_colors: dict[str, str]


class TeacherRoom(_View):
    classroom: str
    student_count: int
    class_names: list[str]


class TeacherEvent(ExamEvent):
    role: str
    patrol_group_name: str | None
    classrooms: list[str]
    assigned_classroom: str | None
    class_names: list[str]
    student_count: int
    room_details: list[TeacherRoom]


class TeacherGanttItem(TeacherInfo):
    events: list[TeacherEvent]


class TeacherGanttResponse(_View):
    teachers: list[TeacherGanttItem]


class TeacherDay(_View):
    date: str
    day_name: str
    slot_code: str


class TeacherDayDistributionItem(_View):
    """固定监考按节计，巡考按同一实际日期的半天计。"""

    teacher_id: int
    teacher_name: str
    total_events: int
    fixed_count: int
    patrol_count: int
    unique_days_count: int
    day_list: list[TeacherDay]


class TeacherDayDistributionResponse(_View):
    teachers: list[TeacherDayDistributionItem]


class ClassExam(ExamEvent):
    status: str
    classroom_name: str
    teacher_names: list[str]


class ClassScheduleResponse(_View):
    class_id: int
    class_name: str
    grade: int | None
    exam_count: int
    exams: list[ClassExam]


class BatchClassScheduleResponse(_View):
    classes: list[ClassScheduleResponse]


class ABAnalysis(_View):
    a_exam_id: int | None
    b_exam_id: int | None
    a_student_count: int
    b_student_count: int
    balance: str
    a_time_slot: str
    b_time_slot: str


class CourseExamsResponse(_View):
    course_id: int
    course_name: str
    course_type: str
    needs_ab: bool
    exams: list[ExamDetail]
    exam_count: int
    ab_analysis: ABAnalysis | None
