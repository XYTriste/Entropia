"""Excel 全量导入入口，七张表作为一个整体预检和写入。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.import_pipeline import import_sheets
from app.services.import_reader import workbook_sheets
from app.services.import_templates import generate_all_in_one_template

__all__ = ["import_all_in_one", "generate_all_in_one_template"]


async def import_all_in_one(db: AsyncSession, file_bytes: bytes, *, dry_run: bool = False) -> dict:
    report = await import_sheets(db, workbook_sheets(file_bytes), dry_run=dry_run)
    return report.model_dump()
