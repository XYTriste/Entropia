"""导入预检和提交的统一响应。实际写入计数与可导入计数分开。"""

from pydantic import BaseModel


class ImportIssue(BaseModel):
    sheet_name: str
    entity: str
    row: int | None
    column: str | None
    cell: str | None
    message: str


class ImportCounts(BaseModel):
    success: bool
    success_count: int
    error_count: int
    errors: list[str]
    warnings: list[str]


class SheetReport(ImportCounts):
    sheet_name: str
    entity: str
    label: str
    total_count: int
    valid_count: int


class ImportReport(ImportCounts):
    dry_run: bool
    committed: bool
    total_count: int
    valid_count: int
    overall_summary: str
    issues: list[ImportIssue]
    sheets: list[SheetReport]

    def to_dict(self) -> dict:
        return self.model_dump()


class ImportResponse(BaseModel):
    code: int
    message: str
    data: ImportReport


class SingleImportResponse(ImportResponse, ImportCounts):
    """单表保留旧客户端使用的顶层计数。新客户端统一读取 data。"""


class ImportValidation(BaseModel):
    """整库导入后的资料完整性检查，与文件的逐行预检分开。"""

    valid: bool
    errors: list[str]
    warnings: list[str]
