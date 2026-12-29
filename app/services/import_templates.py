"""单表和级联 Excel 导入模板共用的列定义。"""

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

# 按外键顺序校验和写入。时段模板单独导入，避免覆盖已使用的日历。
SHEET_ORDER = {
    "majors": "专业",
    "teachers": "教师",
    "classrooms": "教室",
    "classes": "班级",
    "courses": "课程",
    "course-classes": "课程班级关联",
    "students": "学生",
}

TEMPLATE_CONFIG = {
    "teachers": {
        "sheet_name": "教师导入模板",
        "columns": [
            {
                "key": "name",
                "required": True,
                "desc": "教师姓名，字符串，长度≤50",
                "example": "张三",
            },
            {
                "key": "teacher_type",
                "required": True,
                "desc": "教师类型: full_time(专任) 或 part_time(兼职)",
                "example": "full_time",
            },
            {
                "key": "max_slots",
                "required": True,
                "desc": "最大监考场次上限，整数≥0",
                "example": 6,
            },
        ],
        "notes": [
            "教师类型说明: full_time=专任教师，part_time=兼职教师",
            "兼职教师总场次容量建议≥60人次，否则系统会发出警告",
        ],
    },
    "classrooms": {
        "sheet_name": "教室导入模板",
        "columns": [
            {
                "key": "name",
                "required": True,
                "desc": "教室名称，全局唯一，如 A101、J101",
                "example": "A101",
            },
            {"key": "capacity", "required": True, "desc": "容纳人数，整数，如 50", "example": 50},
            {
                "key": "room_type",
                "required": True,
                "desc": "教室类型: regular(普通教室) 或 lecture(阶梯教室)",
                "example": "regular",
            },
            {
                "key": "building",
                "required": False,
                "desc": "所在教学楼名称，如 A教学楼",
                "example": "A教学楼",
            },
            {"key": "floor", "required": False, "desc": "所在楼层，整数，默认1", "example": 1},
        ],
        "notes": [],
    },
    "students": {
        "sheet_name": "学生导入模板",
        "columns": [
            {
                "key": "student_no",
                "required": True,
                "desc": "学号，全局唯一，如 STU000001",
                "example": "STU000001",
            },
            {"key": "name", "required": True, "desc": "学生姓名", "example": "学生1"},
            {
                "key": "class_name",
                "required": True,
                "desc": "班级名称，必须与系统中已存在的班级名称完全一致",
                "example": "计算机科学与技术大一1班",
            },
            {
                "key": "grade",
                "required": True,
                "desc": "年级: 1=大一, 2=大二, 3=大三, 4=大四",
                "example": 1,
            },
        ],
        "notes": [
            "导入前请确保对应班级已存在于系统中",
            "学号全局唯一，重复导入会报错",
        ],
    },
    "courses": {
        "sheet_name": "课程导入模板",
        "columns": [
            {
                "key": "name",
                "required": True,
                "desc": "课程名称，如 高等数学A",
                "example": "高等数学A",
            },
            {
                "key": "course_type",
                "required": True,
                "desc": "课程类型: public(公共课/全校统一) 或 major(专业课/学院自行)",
                "example": "public",
            },
            {
                "key": "needs_ab",
                "required": True,
                "desc": "是否需要分AB卷考试: true/false/1/0",
                "example": "true",
            },
            {
                "key": "dept_assigned_date",
                "required": False,
                "desc": "公共课已分配日期: 1=周一, 2=周二, ..., 5=周五；公共课必填，专业课留空",
                "example": 1,
            },
            {
                "key": "dept_assigned_time_slot_id",
                "required": False,
                "desc": "公共课已分配时段ID，对应时段表主键；公共课必填，专业课留空",
                "example": 1,
            },
        ],
        "notes": [
            "公共课(course_type=public)必须填写 dept_assigned_date 和 dept_assigned_time_slot_id",
            "专业课(course_type=major)不需要填写后两列",
            "needs_ab=true 表示同课程分两场考试(A卷和B卷)",
            "使用系统中真实的时段编号，编号不一定按周次与节次顺序排列。",
            "AB卷公共课: A卷使用指定时段, B卷自动分配为下一个连续时段(T1→T2, T3→T4)",
        ],
    },
    "classes": {
        "sheet_name": "班级导入模板",
        "columns": [
            {
                "key": "name",
                "required": True,
                "desc": "班级名称，如 计算机科学与技术大一1班",
                "example": "计算机科学与技术大一1班",
            },
            {
                "key": "major_name",
                "required": True,
                "desc": "所属专业名称（与专业Sheet中的name对应）",
                "example": "计算机科学与技术",
            },
            {
                "key": "grade",
                "required": True,
                "desc": "年级: 1=大一, 2=大二, 3=大三, 4=大四",
                "example": 1,
            },
            {
                "key": "student_count",
                "required": False,
                "desc": "学生人数，整数，默认0",
                "example": 30,
            },
        ],
        "notes": [
            "支持通过 major_name 引用专业（级联导入推荐）",
            "如需单独导入，也可使用 major_id 列替代 major_name",
            "班级名称和年级联合唯一",
        ],
    },
    "majors": {
        "sheet_name": "专业导入模板",
        "columns": [
            {
                "key": "name",
                "required": True,
                "desc": "专业名称，全局唯一，如 计算机科学与技术",
                "example": "计算机科学与技术",
            },
        ],
        "notes": [],
    },
    "course-classes": {
        "sheet_name": "课程班级关联导入模板",
        "columns": [
            {
                "key": "course_name",
                "required": True,
                "desc": "课程名称，必须与系统中已存在的课程名称完全一致",
                "example": "高等数学A",
            },
            {
                "key": "class_name",
                "required": True,
                "desc": "班级名称，必须与系统中已存在的班级名称完全一致",
                "example": "计算机科学与技术大一1班",
            },
            {
                "key": "grade",
                "required": True,
                "desc": "年级: 1=大一, 2=大二, 3=大三, 4=大四",
                "example": 1,
            },
        ],
        "notes": [
            "导入前请确保对应课程和班级已存在于系统中",
            "同一课程的同一班级在同一 grade 下不能重复关联",
        ],
    },
    "time-slots": {
        "sheet_name": "考试时段导入模板",
        "columns": [
            {
                "key": "day_of_week",
                "required": True,
                "desc": "星期: 1=周一, 2=周二, 3=周三, 4=周四, 5=周五",
                "example": 1,
            },
            {
                "key": "slot_code",
                "required": True,
                "desc": "时段编码: T1/T2/T3/T4",
                "example": "T1",
            },
            {
                "key": "start_time",
                "required": True,
                "desc": "开始时间，格式 HH:MM",
                "example": "08:30",
            },
            {
                "key": "end_time",
                "required": True,
                "desc": "结束时间，格式 HH:MM",
                "example": "10:10",
            },
            {
                "key": "is_continuous",
                "required": False,
                "desc": "是否与下一场连续: true/false",
                "example": "true",
            },
        ],
        "notes": [
            "标准时段参考:",
            "周一到周五，每天4个时段",
            "上午: T1=08:30-10:10, T2=10:20-12:00",
            "下午: T3=14:00-15:40, T4=15:50-17:30",
            "同一(day_of_week, slot_code)组合不能重复",
        ],
    },
}


def _populate(ws, columns):
    # 样式定义
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    example_fill = PatternFill(start_color="E7F3FF", end_color="E7F3FF", fill_type="solid")

    # ===== 数据 Sheet =====
    # 第1行: 表头（必填列加 * 前缀）
    for col_idx, col in enumerate(columns, 1):
        header_text = f"*{col['key']}" if col.get("required") else col["key"]
        cell = ws.cell(row=1, column=col_idx, value=header_text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # 第2行: 示例数据（浅蓝背景标注）
    for col_idx, col in enumerate(columns, 1):
        cell = ws.cell(row=2, column=col_idx, value=col.get("example", ""))
        cell.fill = example_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # 自动调整列宽
    for col_idx, col in enumerate(columns, 1):
        max_len = max(
            len(str(col["key"])) + 2,
            len(str(col.get("desc", ""))),
            len(str(col.get("example", ""))),
            12,
        )
        col_letter = ws.cell(row=1, column=col_idx).column_letter
        ws.column_dimensions[col_letter].width = min(max_len + 4, 50)


def generate_all_in_one_template() -> bytes:
    """为全量导入生成七张示例表，列定义与单表保持一致。"""
    book = Workbook()
    book.remove(book.active)
    for entity, label in SHEET_ORDER.items():
        _populate(book.create_sheet(title=label), TEMPLATE_CONFIG[entity]["columns"])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def generate_excel_template(entity: str) -> bytes:
    """生成指定实体的 Excel 导入模板

    数据 Sheet:
        第1行: 列名（必填列前缀带 *）
        第2行: 示例数据
    说明 Sheet:
        列说明表格 + 注意事项
    """
    if entity not in TEMPLATE_CONFIG:
        raise ValueError(f"不支持的实体类型: {entity}")

    config = TEMPLATE_CONFIG[entity]
    columns = config["columns"]
    wb = Workbook()
    ws = wb.active
    ws.title = config["sheet_name"]

    _populate(ws, columns)

    # ===== 说明 Sheet =====
    ws_info = wb.create_sheet("填写说明")
    ws_info.cell(row=1, column=1, value=f"{config['sheet_name']} - 填写说明")
    title_cell = ws_info.cell(row=1, column=1)
    title_cell.font = Font(bold=True, size=14)
    ws_info.merge_cells(start_row=1, start_column=1, end_row=1, end_column=4)

    # 列说明表头
    info_header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    info_header_font = Font(color="FFFFFF", bold=True, size=11)
    info_headers = [("列名", 20), ("是否必填", 12), ("说明", 60), ("示例", 20)]
    for col_idx, (text, width) in enumerate(info_headers, 1):
        cell = ws_info.cell(row=3, column=col_idx, value=text)
        cell.fill = info_header_fill
        cell.font = info_header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws_info.column_dimensions[cell.column_letter].width = width

    # 列说明内容
    for i, col in enumerate(columns):
        r = 4 + i
        ws_info.cell(row=r, column=1, value=col["key"])
        req_cell = ws_info.cell(row=r, column=2, value="是" if col.get("required") else "否")
        if col.get("required"):
            req_cell.font = Font(color="FF0000", bold=True)
        ws_info.cell(row=r, column=3, value=col.get("desc", ""))
        ws_info.cell(row=r, column=3).alignment = Alignment(wrap_text=True, vertical="top")
        ws_info.cell(row=r, column=4, value=col.get("example", ""))

    # 额外说明
    notes = config.get("notes", [])
    row = 4 + len(columns) + 2
    ws_info.cell(row=row, column=1, value="注意事项：")
    ws_info.cell(row=row, column=1).font = Font(bold=True, size=12)
    default_notes = [
        "1. 请保留第一行表头（含 * 前缀），不要修改列名",
        "2. 示例数据可以删除，从第2行开始填写真实数据",
        "3. 带 * 号的列为必填项，留空会导致导入失败",
        "4. 保存为 .xlsx 格式后上传",
    ]
    for i, note in enumerate(default_notes + notes):
        ws_info.cell(row=row + 1 + i, column=1, value=note)
        ws_info.cell(row=row + 1 + i, column=1).alignment = Alignment(wrap_text=True)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.read()
