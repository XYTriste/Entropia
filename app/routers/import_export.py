"""
考试排考系统 - 导入导出路由

提供 CSV 导入和多种格式导出:
- CSV 导入: 教师、教室、学生、课程、课程-班级关联
- 数据校验
- Excel 导出 (多 Sheet)
- JSON 导出
- SQL 导出
"""

import io
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, StrictBool
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.base import CN_TZ
from app.models.class_ import Class
from app.models.classroom import Classroom
from app.models.course import Course
from app.models.course_class import CourseClass
from app.models.major import Major
from app.models.student import Student
from app.models.teacher import Teacher
from app.models.time_slot import TimeSlot
from app.schemas.exports import ExportResponse
from app.schemas.responses import ClearResult, Result
from app.services.data_guard import (
    BASE_MODELS,
    guard_delete,
    guard_template_change,
    lock_schedule_inputs,
)
from app.services.export_service import (
    export_excel,
    export_json,
    export_sql,
    export_teacher_stats_excel,
)
from app.services.import_reports import (
    ImportReport,
    ImportResponse,
    ImportValidation,
    SingleImportResponse,
)
from app.services.import_service import (
    generate_excel_template,
    import_classrooms_csv,
    import_course_classes_csv,
    import_courses_csv,
    import_excel,
    import_students_csv,
    import_teachers_csv,
    validate_all_data,
)
from app.services.import_service_allinone import generate_all_in_one_template, import_all_in_one
from app.services.time_slot_templates import init_time_slots_sync

router = APIRouter()


# ============================================================
# CSV 导入
# ============================================================


def _single_response(report: ImportReport) -> dict:
    """旧单表接口仍提供顶层结果，新客户端可统一读取 data。"""
    data = report.model_dump()
    return {
        "code": 0,
        "message": report.overall_summary,
        "data": data,
        **{
            key: data[key]
            for key in ("success", "success_count", "error_count", "errors", "warnings")
        },
    }


async def _import_csv(file, db, handler, dry_run: bool) -> dict:
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="请上传 CSV 文件")
    try:
        content = (await file.read()).decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV 文件应使用 UTF-8 编码") from exc
    return _single_response(await handler(db, content, dry_run=dry_run))


@router.post("/import/teachers", response_model=SingleImportResponse)
async def import_teachers(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(False),
) -> dict:
    """预检或导入教师 CSV 文件。"""
    return await _import_csv(file, db, import_teachers_csv, dry_run)


@router.post("/import/classrooms", response_model=SingleImportResponse)
async def import_classrooms(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(False),
) -> dict:
    """预检或导入教室 CSV 文件。"""
    return await _import_csv(file, db, import_classrooms_csv, dry_run)


@router.post("/import/students", response_model=SingleImportResponse)
async def import_students(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(False),
) -> dict:
    """预检或导入学生 CSV 文件。"""
    return await _import_csv(file, db, import_students_csv, dry_run)


@router.post("/import/courses", response_model=SingleImportResponse)
async def import_courses(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(False),
) -> dict:
    """预检或导入课程 CSV 文件。"""
    return await _import_csv(file, db, import_courses_csv, dry_run)


@router.post("/import/course-classes", response_model=SingleImportResponse)
async def import_course_classes(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(False),
) -> dict:
    """预检或导入课程-班级关联 CSV 文件。"""
    return await _import_csv(file, db, import_course_classes_csv, dry_run)


# ============================================================
# 数据校验
# ============================================================


@router.get("/import/validate", response_model=Result[ImportValidation])
async def validate_data(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """校验全部数据的完整性与一致性"""
    result = await validate_all_data(db)
    return {"code": 0, "message": "success", "data": result}


# ============================================================
# Excel 导出
# ============================================================


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def download_responses(media_type: str):
    return {
        200: {"content": {media_type: {"schema": {"type": "string", "format": "binary"}}}},
        404: {"description": "版本不存在"},
        409: {"description": "没有完整可还原的排考明细"},
    }


async def exportable_version(
    version_id: int | None = Query(
        None, ge=1, le=2147483647, description="不传读取现行考表，指定编号只读取该版本的明细"
    ),
    db: AsyncSession = Depends(get_db),
) -> int | None:
    """报表包含多次查询，持有共享锁直到完成审计，避免混用两次发布的明细。"""
    await lock_schedule_inputs(db)
    return version_id


def attachment(content, version_id, *, stats=False, sql=False) -> Response:
    extension = "sql" if sql else "xlsx"
    name = "teacher_invigilation_stats" if stats else "exam_schedule"
    label = "教师监考场次统计表" if stats else "排考结果"
    suffix = f"_v{version_id}" if version_id else ""
    if stats:
        suffix += datetime.now(CN_TZ).strftime("_%Y-%m-%d")
    filename = f"{name}{suffix}.{extension}"
    utf8 = quote(f"{label}{suffix}.{extension}")
    return Response(
        content=content,
        media_type="text/plain" if sql else XLSX,
        headers={
            "Content-Disposition": f"attachment; filename=\"{filename}\"; filename*=UTF-8''{utf8}"
        },
    )


@router.get("/export/excel", response_class=Response, responses=download_responses(XLSX))
async def export_excel_file(
    version_id: int | None = Depends(exportable_version),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """导出排考明细、分班和监考 Excel。"""
    return attachment(await export_excel(db, version_id=version_id), version_id)


@router.get("/export/teacher-stats", response_class=Response, responses=download_responses(XLSX))
async def export_teacher_stats_file(
    version_id: int | None = Depends(exportable_version),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """按真实考试日期导出教师监考场次统计表。"""
    return attachment(
        await export_teacher_stats_excel(db, version_id=version_id), version_id, stats=True
    )


@router.get("/export/json", response_model=ExportResponse)
async def export_json_file(
    version_id: int | None = Depends(exportable_version),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """导出同一份考表的考试、分班、教师岗位、巡考和工作量。"""
    result = await export_json(db, version_id=version_id)
    return {"code": 0, "message": "success", "data": result}


@router.get("/export/sql", response_class=Response, responses=download_responses("text/plain"))
async def export_sql_file(
    version_id: int | None = Depends(exportable_version),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """导出供隔离库核对的排考明细 SQL。恢复基础资料或版本历史须使用数据库备份。"""
    return attachment(await export_sql(db, version_id=version_id), version_id, sql=True)


# ============================================================
# Excel 模板下载
# ============================================================


@router.get(
    "/templates/all-in-one", response_class=StreamingResponse, responses=download_responses(XLSX)
)
async def download_all_in_one_template():
    """下载全量数据导入模板（多Sheet）"""
    excel_bytes = generate_all_in_one_template()
    return StreamingResponse(
        io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=all_in_one_template.xlsx"},
    )


@router.get(
    "/templates/{entity}", response_class=StreamingResponse, responses=download_responses(XLSX)
)
async def download_template(entity: str):
    """下载指定实体的 Excel 导入模板"""
    try:
        excel_bytes = generate_excel_template(entity)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return StreamingResponse(
        io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={entity}_template.xlsx"},
    )


# ============================================================
# Excel 批量导入
# ============================================================


@router.post("/import-excel/{entity}", response_model=SingleImportResponse)
async def import_excel_endpoint(
    entity: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(False),
) -> dict:
    """Excel 批量导入数据"""
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式的 Excel 文件")

    file_bytes = await file.read()
    report = await import_excel(db, file_bytes, entity, dry_run=dry_run)
    return _single_response(report)


# ============================================================
# 批量删除
# ============================================================


class BatchDeleteRequest(BaseModel):
    ids: list[int]


# 实体到模型和主键的映射
ENTITY_MODEL_MAP = {
    "teachers": (Teacher, "id"),
    "classrooms": (Classroom, "id"),
    "students": (Student, "id"),
    "courses": (Course, "id"),
    "classes": (Class, "id"),
    "majors": (Major, "id"),
    "course-classes": (CourseClass, "id"),
    "time-slots": (TimeSlot, "id"),
}


@router.post("/batch-delete/{entity}", response_model=dict)
async def batch_delete(
    entity: str,
    req: BatchDeleteRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """批量删除指定实体的数据

    请求体: { "ids": [1, 2, 3] }
    """
    if entity not in ENTITY_MODEL_MAP:
        raise HTTPException(status_code=400, detail=f"不支持的实体类型: {entity}")

    ids = req.ids
    if not ids:
        raise HTTPException(status_code=400, detail="ids 不能为空")

    model, pk_field = ENTITY_MODEL_MAP[entity]

    await guard_delete(db, model, ids)
    result = await db.execute(delete(model).where(getattr(model, pk_field).in_(ids)))
    await db.commit()
    deleted_count = result.rowcount

    return {
        "code": 0,
        "message": "删除成功",
        "data": {"deleted_count": deleted_count},
    }


# ============================================================
# 补齐标准时段模板
# ============================================================


@router.post("/init-time-slots", response_model=dict)
async def init_time_slots(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """仅补齐缺失的周模板，保留已有主键、自定义时间和课程引用。"""
    await guard_template_change(db)
    try:
        inserted = await db.run_sync(init_time_slots_sync)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await db.flush()
    rows = await db.execute(
        select(
            TimeSlot.id,
            TimeSlot.day_of_week,
            TimeSlot.slot_code,
            TimeSlot.start_time,
            TimeSlot.end_time,
        )
        .where(TimeSlot.exam_date.is_(None))
        .order_by(TimeSlot.day_of_week, TimeSlot.slot_code)
    )
    return {
        "code": 0,
        "message": f"补齐 {inserted} 条标准时段模板，原有时段保持不变",
        "data": {
            "inserted_count": inserted,
            "slots": [dict(row) for row in rows.mappings()],
        },
    }


# ============================================================
# 全量数据级联导入
# ============================================================


@router.post("/import-excel-all", response_model=ImportResponse)
async def import_excel_all_endpoint(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    dry_run: bool = Query(False),
) -> dict:
    """全量数据级联导入（单文件多Sheet）"""
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式的 Excel 文件")

    file_bytes = await file.read()
    result = await import_all_in_one(db, file_bytes, dry_run=dry_run)
    return {"code": 0, "message": result["overall_summary"], "data": result}


# ============================================================
# 一键清除基础数据
# ============================================================


class ClearDataRequest(BaseModel):
    confirm: StrictBool = False
    preserve_audit_logs: StrictBool = True


@router.post("/clear-data", response_model=Result[ClearResult])
async def clear_all_data(
    req: ClearDataRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """仅在没有排考记录或版本时清空基础资料，保留所有时段、配置和审计日志。"""
    if not req.confirm:
        raise HTTPException(status_code=400, detail="需明确确认清空基础数据。")
    if not req.preserve_audit_logs:
        raise HTTPException(status_code=409, detail="清空基础资料时必须保留审计日志。")

    await guard_delete(db)
    # 不级联清空整库，任何一步失败均由 get_db 回滚整个请求。
    cleared = {}
    try:
        for model in BASE_MODELS:
            result = await db.execute(delete(model))
            cleared[model.__tablename__] = f"已清空 {result.rowcount} 条"
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="仍有数据关联，清空操作已取消。") from exc
    return {
        "code": 0,
        "message": "基础数据清除完成",
        "data": {
            "cleared": cleared,
            "preserved": ["time_slots", "audit_logs", "schedule_versions", "schedule_configs"],
        },
    }
