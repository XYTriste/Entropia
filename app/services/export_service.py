"""Excel、JSON 与 SQL 都使用同一份逐场、逐室、逐岗的报表数据。"""

from collections import defaultdict
from io import BytesIO
from unicodedata import east_asian_width

from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.exports import ReportSlot
from app.services.export_data import ExportData, load_export
from app.services.export_sql import render_sql
from app.services.result_data import DAY_NAMES

STATS = "教师监考场次统计表"
HEADER_FILL = PatternFill(fgColor="366092", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
EDGE = Side(style="thin", color="C3CFDF")
BORDER = Border(left=EDGE, right=EDGE, top=EDGE, bottom=EDGE)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
NORMAL = Alignment(vertical="center", wrap_text=True)


def _write_row(sheet, row, values, *, header=False):
    """按文本写入所有字符串，保留以等号开头的课程、教师、班级名和分组名。"""
    if row > 1048576 or len(values) > 16384:
        raise HTTPException(409, "报表超出 Excel 单表的行列限制。")
    for i, value in enumerate(values, 1):
        cell = sheet.cell(row, i)
        if isinstance(value, str):
            if len(value) > 32767:
                raise HTTPException(409, "单元格文本过长，无法完整导出 Excel。")
            cell.value = value
            cell.data_type = "s"
        else:
            cell.value = value
        cell.border = BORDER
        cell.alignment = CENTER if header else NORMAL
        if header:
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
    if header:
        sheet.row_dimensions[row].height = 23


def _sheet(wb, name, header, records):
    ws = wb.create_sheet(name)
    _write_row(ws, 1, header, header=True)
    for row, record in enumerate(records, 2):
        _write_row(ws, row, record)
    for i, column in enumerate(ws.columns, 1):
        width = max(
            sum(2 if east_asian_width(c) in "WFA" else 1 for c in str(cell.value or ""))
            for cell in column
        )
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 3, 10), 44)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _date(slot: ReportSlot):
    return slot.exam_date or DAY_NAMES[slot.day_of_week]


def _when(slot: ReportSlot):
    day = DAY_NAMES[slot.day_of_week]
    if slot.exam_date:
        day = f"{slot.exam_date} {day}"
    return [day, slot.slot_code, f"{slot.start_time}-{slot.end_time}"]


def _rooms(data: ExportData):
    overview, notices, signin = [], [], []
    for index, exam in enumerate(data.report.exams, 1):
        course = [exam.course_name, exam.exam_label]
        when = _when(exam.time_slot)
        for room in exam.classrooms:
            staff = "、".join(
                p.teacher_name
                for p in exam.teachers
                if p.role == "fixed" and p.classroom_id == room.classroom_id
            )
            signin.append([room.classroom_name, *when, *course, room.total_students, staff])
            base = [index, *course, *when, room.classroom_name, staff]
            if not room.classes:
                overview.append([*base, None, room.total_students])
            for group in room.classes:
                overview.append([*base, group.class_name, group.student_count])
                notices.append(
                    [
                        group.class_name,
                        data.grades.get(group.class_id),
                        *when,
                        *course,
                        room.classroom_name,
                        group.student_count,
                    ]
                )
    return overview, notices, signin


def _teacher_rows(data: ExportData):
    """固定监考按室列出，巡考按节次列出，同一节次的多门课程合并显示。"""
    records = {}
    for exam in data.report.exams:
        rooms = {r.classroom_id: r.classroom_name for r in exam.classrooms}
        for post in exam.teachers:
            slot = exam.time_slot
            key = (
                post.teacher_name,
                post.teacher_id,
                _date(slot),
                slot.slot_code,
                post.role,
                post.classroom_id,
            )
            kind = {"full_time": "专任", "part_time": "兼职"}.get(
                data.teacher_types.get(post.teacher_id)
            )
            role = "固定监考" if post.role == "fixed" else "流动监考"
            location = (
                rooms.get(post.classroom_id) if post.role == "fixed" else post.patrol_group_name
            )
            record = records.setdefault(
                key, [post.teacher_name, kind, *_when(slot), [], [], role, location]
            )
            record[5].append(exam.course_name)
            if exam.exam_label:
                record[6].append(exam.exam_label)
    for key in sorted(records):
        row = records[key]
        row[5] = "、".join(row[5])
        row[6] = "、".join(row[6])
        yield row


def _patrol_rows(data: ExportData):
    teams = {p.time_slot_id: p for p in data.report.patrol_teachers}
    groups = {
        (e.time_slot.id, t.teacher_id): t.patrol_group_name
        for e in data.report.exams
        for t in e.teachers
        if t.role == "patrol" and t.patrol_group_name
    }
    for sid, slot in data.slots.items():
        team = teams.get(sid)
        names = []
        if team:
            for tid, name in zip(team.teacher_ids, team.teacher_names, strict=True):
                group = groups.get((sid, tid))
                names.append(f"{name}（{group}）" if group else name)
        yield [*_when(slot), *names]


def _stats(wb, data: ExportData):
    """每个真实日期保留四节，逐节标记值守，合计栏按固定逐节、巡考半天计。"""
    ws = wb.create_sheet(STATS)
    days = defaultdict(dict)
    for sid, slot in data.slots.items():
        days[_date(slot)][slot.slot_code] = sid
    header = ["序号", "学院", "教工号", "姓名", "联系电话", "类别", "本次承担任务", "承担监考场次"]
    for day in days:
        header.extend([day, None, None, None])
    _write_row(ws, 1, header, header=True)
    _write_row(ws, 2, [None] * 8 + ["1", "2", "3", "4"] * len(days), header=True)
    for i in range(len(days)):
        start = 9 + i * 4
        ws.merge_cells(start_row=1, start_column=start, end_row=1, end_column=start + 3)
    for seq, teacher in enumerate(data.report.teacher_workload, 1):
        tid = teacher.teacher_id
        kind = {"full_time": "专职", "part_time": "兼职"}.get(data.teacher_types.get(tid))
        values = [seq, None, None, teacher.teacher_name, None, kind, None, teacher.total_slots]
        for slots in days.values():
            values.extend(
                1 if slots.get(f"T{i}") in data.occupied[tid] else None for i in range(1, 5)
            )
        _write_row(ws, seq + 2, values)
    for col, width in enumerate([7, 12, 12, 18, 14, 10, 16, 16] + [6] * (4 * len(days)), 1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.freeze_panes = "I3"


def _workbook(data: ExportData, *, stats_only=False):
    wb = Workbook()
    report = data.report
    status = {"draft": "草稿", "published": "已发布", "archived": "归档"}
    scope = status.get(report.version_status, "现行考表")
    if report.version_id:
        scope += f" · 版本 #{report.version_id}"
    if report.period_id:
        scope += f" · 批次 #{report.period_id}"
    wb.properties.title = f"{STATS if stats_only else '排考结果'} · {scope}"
    wb.properties.description = f"导出时间 {report.export_time}"
    wb.remove(wb.active)
    if not stats_only:
        overview, notices, signin = _rooms(data)
        _sheet(
            wb,
            "排考总览表",
            [
                "序号",
                "课程名称",
                "AB卷",
                "星期",
                "时段",
                "时间",
                "教室",
                "监考教师",
                "班级",
                "人数",
            ],
            overview,
        )
        _sheet(
            wb,
            "教师监考表",
            ["教师姓名", "教师类型", "星期", "时段", "时间", "课程", "AB卷", "监考角色", "教室"],
            _teacher_rows(data),
        )
        _sheet(
            wb,
            "班级通知表",
            ["班级名称", "年级", "星期", "时段", "时间", "课程", "AB卷", "考场", "考生数"],
            notices,
        )
        _sheet(
            wb,
            "考场签到表",
            ["教室名称", "星期", "时段", "时间", "课程", "AB卷", "应到人数", "监考教师"],
            signin,
        )
        width = max(3, max((len(t.teacher_ids) for t in data.report.patrol_teachers), default=0))
        _sheet(
            wb,
            "流动监考巡查表",
            ["星期", "时段", "时间", *(f"流动监考{i+1}" for i in range(width))],
            _patrol_rows(data),
        )
    _stats(wb, data)
    for sheet in wb:
        sheet.oddHeader.center.text = scope
        sheet.oddFooter.right.text = "第 &P 页，共 &N 页"
    output = BytesIO()
    wb.save(output)
    return output.getvalue()


async def export_excel(db: AsyncSession, version_id: int | None = None) -> bytes:
    return _workbook(await load_export(db, version_id))


async def export_teacher_stats_excel(db: AsyncSession, version_id: int | None = None) -> bytes:
    return _workbook(await load_export(db, version_id), stats_only=True)


async def export_json(db: AsyncSession, version_id: int | None = None) -> dict:
    return (await load_export(db, version_id)).report.model_dump(mode="json")


async def export_sql(db: AsyncSession, version_id: int | None = None) -> str:
    return render_sql((await load_export(db, version_id)).report)
