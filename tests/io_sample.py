"""用于导入、排考、发布和下载验收的合成数据，基于真实模板构造。"""

from io import BytesIO

from openpyxl import load_workbook

from app.services.import_templates import generate_all_in_one_template


def sample_workbook(*, invalid=False) -> bytes:
    book = load_workbook(BytesIO(generate_all_in_one_template()))
    book["课程"]["C2"] = "false"
    book["班级"]["D2"] = 1
    for n in range(5):
        book["教师"].append([f"验收教师{n}", "full_time", 6])
    if invalid:
        # 最后一张表故意填错，验证前六表仍为零写入。
        book["学生"]["C2"] = "未登记班级"
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()
