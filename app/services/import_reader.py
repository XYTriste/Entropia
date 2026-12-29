"""保留 Excel 和 CSV 的真实行列，解析阶段不操作数据库。"""

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import time

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from app.services.import_reports import ImportIssue, ImportReport, SheetReport
from app.services.import_templates import SHEET_ORDER, TEMPLATE_CONFIG


@dataclass
class Sheet:
    name: str
    entity: str
    columns: dict[str, int] = field(default_factory=dict)
    rows: list[tuple[int, dict[str, str]]] = field(default_factory=list)
    issues: list[ImportIssue] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    valid_count: int = 0

    def error(self, message, row=None, column=None, *, index=None):
        index = index or self.columns.get(column)
        cell = f"{get_column_letter(index)}{row}" if index and row else None
        self.issues.append(
            ImportIssue(
                sheet_name=self.name,
                entity=self.entity,
                row=row,
                column=column,
                cell=cell,
                message=message,
            )
        )

    def summary(self, committed):
        errors = []
        for issue in self.issues:
            line = f"第{issue.row}行" if issue.row else ""
            column = f" {issue.column}" if issue.column else ""
            errors.append(f"{self.name} {line}{column}: {issue.message}")
        return SheetReport(
            sheet_name=self.name,
            entity=self.entity,
            label=SHEET_ORDER.get(self.entity, self.name),
            success=not errors,
            total_count=len(self.rows),
            valid_count=self.valid_count,
            success_count=self.valid_count if committed else 0,
            error_count=len(errors),
            errors=errors,
            warnings=self.warnings,
        )


def report_for(sheets: list[Sheet], dry_run: bool) -> ImportReport:
    issues = [i for sheet in sheets for i in sheet.issues]
    valid = sum(s.valid_count for s in sheets)
    committed = not dry_run and not issues and valid > 0
    results = [s.summary(committed) for s in sheets]
    total = sum(s.total_count for s in results)
    if issues:
        summary = f"共 {total} 行，发现 {len(issues)} 处错误，未写入任何数据"
    elif dry_run:
        summary = f"预检通过，{valid} 行可导入，尚未写入"
    else:
        summary = f"已导入 {valid} 行"
    return ImportReport(
        dry_run=dry_run,
        committed=committed,
        success=not issues,
        valid_count=valid,
        total_count=total,
        success_count=valid if committed else 0,
        error_count=len(issues),
        overall_summary=summary,
        issues=issues,
        sheets=results,
        errors=[e for s in results for e in s.errors],
        warnings=[w for s in results for w in s.warnings],
    )


def _table(sheet, records):
    header = next(records, None)
    if not header or not any(v.strip() for v in header[1]):
        sheet.error("文件格式错误，缺少表头", 1, index=1)
        return
    columns = TEMPLATE_CONFIG[sheet.entity]["columns"]
    required = [c["key"] for c in columns if c["required"]]
    allowed = {c["key"] for c in columns}
    if sheet.entity == "classes":
        allowed.add("major_id")
    keys = [v.strip().removeprefix("*").strip().lower() for v in header[1]]
    for index, key in enumerate(keys, 1):
        if not key:
            continue
        if key not in allowed:
            sheet.error("无法识别的列名", 1, key, index=index)
        elif key in sheet.columns:
            sheet.error("表头列名重复", 1, key, index=index)
        else:
            sheet.columns[key] = index
    if sheet.entity == "classes" and "major_id" in sheet.columns:
        required.remove("major_name")
    missing = [key for key in required if key not in sheet.columns]
    if missing:
        sheet.error("缺少必要列: " + ", ".join(missing), 1, missing[0])

    for line, raw, bad in records:
        # 没有单元格内容的行允许留作间隔，仅填写空格的记录需显式指出。
        if not any(raw) and not bad:
            continue
        values = [v.strip() for v in raw]
        if not any(values) and not bad:
            idx = next(i for i, v in enumerate(raw, 1) if v)
            key = keys[idx - 1] if idx <= len(keys) else None
            sheet.error("数据行只有空白字符，请填写实际值或删除该行", line, key, index=idx)
        for index, value in enumerate(values, 1):
            key = keys[index - 1] if index <= len(keys) else ""
            if index in bad:
                sheet.error(
                    "请填写实际值，不能使用公式、错误值或不精确的长学号",
                    line,
                    key or None,
                    index=index,
                )
            elif value and not key:
                sheet.error("存在没有表头的数据列", line, get_column_letter(index), index=index)
        row = {
            key: values[index - 1] if index <= len(values) else ""
            for key, index in sheet.columns.items()
        }
        sheet.rows.append((line, row))
    if not sheet.rows and not sheet.issues:
        first = min(sheet.columns, key=sheet.columns.get)
        sheet.error("文件为空或没有数据行，请从第2行填写", 2, first)


def csv_sheet(content: str, entity: str) -> Sheet:
    sheet = Sheet(SHEET_ORDER[entity], entity)
    reader = csv.reader(io.StringIO(content.lstrip("\ufeff"), newline=""), strict=True)

    def records():
        start = 1
        for values in reader:
            yield start, values, set()
            start = reader.line_num + 1

    try:
        _table(sheet, records())
    except csv.Error:
        sheet.error("CSV 格式不正确", reader.line_num)
    return sheet


def _records(ws):
    # read_only 工作表可能有错误的 dimension，按实际 XML 顺序读取。
    ws.reset_dimensions()
    identifiers = set()
    for line, cells in enumerate(ws.iter_rows(), 1):
        values = []
        bad = set()
        for index, cell in enumerate(cells, 1):
            value = cell.value
            if cell.data_type in ("f", "e"):
                bad.add(index)
            if isinstance(value, time) and not value.second and not value.microsecond:
                value = value.strftime("%H:%M")
            if index in identifiers and type(value) in (int, float):
                if not isinstance(value, int) or abs(value) >= 10**15:
                    bad.add(index)
                elif re.fullmatch("0{1,20}", cell.number_format):
                    value = str(value).zfill(len(cell.number_format))
            text = str(value) if value is not None else ""
            if line == 1 and text.strip().removeprefix("*").strip().lower() == "student_no":
                identifiers.add(index)
            values.append(text)
        yield line, values, bad


def _invalid(name, entity, message):
    sheet = Sheet(name, entity)
    sheet.error(message)
    return sheet


def workbook_sheets(content: bytes, entity: str | None = None) -> list[Sheet]:
    """全量工作簿必须包含七张业务表。按名称识别，按外键顺序处理。"""
    if entity is not None and entity not in TEMPLATE_CONFIG:
        return [_invalid("工作簿", entity, "不支持的实体类型")]
    aliases = {
        alias.lower(): key
        for key, label in SHEET_ORDER.items()
        for alias in (key, key.replace("-", ""), label, TEMPLATE_CONFIG[key]["sheet_name"])
    }
    for label in (
        "time-slots",
        "timeslots",
        "考试时段",
        TEMPLATE_CONFIG["time-slots"]["sheet_name"],
    ):
        aliases[label] = "time-slots"
    try:
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=False, keep_links=False)
        try:
            if entity is not None:
                tabs = [ws for ws in book.worksheets if ws.title.strip() != "填写说明"]
                if len(tabs) != 1:
                    return [_invalid("工作簿", entity, "单表导入必须恰有一张数据工作表")]
                ws = tabs[0]
                if aliases.get(ws.title.strip().lower(), entity) != entity:
                    return [_invalid(ws.title, entity, "工作表名称与所选导入类型不符")]
                sheet = Sheet(ws.title, entity)
                _table(sheet, _records(ws))
                return [sheet]
            mapped = {}
            extra = []
            for ws in book.worksheets:
                key = aliases.get(ws.title.strip().lower())
                if key not in SHEET_ORDER:
                    extra.append(_invalid(ws.title, "", "未知工作表，无法确认导入范围"))
                elif key in mapped:
                    extra.append(_invalid(ws.title, key, "同一类型的工作表重复"))
                else:
                    mapped[key] = ws
            sheets = []
            for key, label in SHEET_ORDER.items():
                if key not in mapped:
                    sheets.append(_invalid(label, key, "全量工作簿缺少工作表"))
                    continue
                ws = mapped[key]
                sheet = Sheet(ws.title, key)
                _table(sheet, _records(ws))
                sheets.append(sheet)
            return sheets + extra
        finally:
            book.close()
    except Exception:
        # openpyxl/ZIP/XML 对损坏工作簿可能返回不同类型的异常，响应不泄露原始内容。
        return [_invalid("工作簿", entity or "", "Excel 解析失败，请检查文件完整性和 .xlsx 格式")]
