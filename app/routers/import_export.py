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

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from pydantic import BaseModel, StrictBool
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.class_ import Class
from app.models.classroom import Classroom
from app.models.course import Course
from app.models.course_class import CourseClass
from app.models.major import Major
from app.models.schedule_version import ScheduleVersion, ScheduleVersionStatus
from app.models.student import Student
from app.models.teacher import Teacher
from app.models.time_slot import TimeSlot
from app.services.data_guard import BASE_MODELS, guard_delete, guard_template_change, lock_schedule_inputs
from app.services.export_service import export_excel, export_json, export_sql, export_teacher_stats_excel
from app.services.import_service import (
    import_classrooms_csv,
    import_course_classes_csv,
    import_courses_csv,
    import_students_csv,
    import_teachers_csv,
    validate_all_data,
    generate_excel_template,
    import_excel,
)
from app.services.import_service_allinone import import_all_in_one, generate_all_in_one_template
from app.services.time_slot_templates import init_time_slots_sync

router = APIRouter()


# ============================================================
# CSV 导入
# ============================================================


@router.post("/import/teachers", response_model=dict)
async def import_teachers(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """CSV 导入教师"""
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="请上传 CSV 文件")

    content = (await file.read()).decode("utf-8-sig")
    report = await import_teachers_csv(db, content)
    await db.commit()
    return {"code": 0, **report.to_dict()}


@router.post("/import/classrooms", response_model=dict)
async def import_classrooms(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """CSV 导入教室"""
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="请上传 CSV 文件")

    content = (await file.read()).decode("utf-8-sig")
    report = await import_classrooms_csv(db, content)
    await db.commit()
    return {"code": 0, **report.to_dict()}


@router.post("/import/students", response_model=dict)
async def import_students(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """CSV 导入学生"""
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="请上传 CSV 文件")

    content = (await file.read()).decode("utf-8-sig")
    report = await import_students_csv(db, content)
    await db.commit()
    return {"code": 0, **report.to_dict()}


@router.post("/import/courses", response_model=dict)
async def import_courses(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """CSV 导入课程"""
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="请上传 CSV 文件")

    content = (await file.read()).decode("utf-8-sig")
    report = await import_courses_csv(db, content)
    await db.commit()
    return {"code": 0, **report.to_dict()}


@router.post("/import/course-classes", response_model=dict)
async def import_course_classes(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """CSV 导入课程-班级关联"""
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="请上传 CSV 文件")

    content = (await file.read()).decode("utf-8-sig")
    report = await import_course_classes_csv(db, content)
    await db.commit()
    return {"code": 0, **report.to_dict()}


# ============================================================
# 数据校验
# ============================================================


@router.get("/import/validate", response_model=dict)
async def validate_data(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """校验全部数据的完整性与一致性"""
    result = await validate_all_data(db)
    return {"code": 0, "message": "success", "data": result}


# ============================================================
# Excel 导出
# ============================================================


async def exportable_version(
    version_id: int | None = Query(None, description="仅可导出现行已发布考表"),
    db: AsyncSession = Depends(get_db),
) -> int | None:
    """快照导出尚不能可靠还原分班与监考，避免生成错版或空文件。"""
    # 阻止导出读取明细途中被另一个请求切换版本。
    await lock_schedule_inputs(db)
    if version_id is None:
        return None
    version = await db.get(ScheduleVersion, version_id, populate_existing=True)
    if version is None:
        raise HTTPException(404, "指定版本不存在。")
    if version.status != ScheduleVersionStatus.PUBLISHED:
        raise HTTPException(409, "草稿和归档版本暂不支持可靠导出，请先查看版本详情。")
    return version_id


@router.get("/export/excel")
async def export_excel_file(
    version_id: int | None = Depends(exportable_version),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Excel 导出排考结果 (多 Sheet)

    - 不指定 version_id：导出所有已排考的考试
    - 指定 version_id：仅支持当前已发布版本
    """
    excel_bytes = await export_excel(db, version_id=version_id)
    # 使用 ASCII 文件名 + RFC 5987 中文文件名
    filename_ascii = f"exam_schedule_v{version_id}.xlsx" if version_id else "exam_schedule.xlsx"
    filename_cn = f"排考结果_v{version_id}.xlsx" if version_id else "排考结果.xlsx"
    # RFC 5987: filename*=UTF-8''%XX%XX%XX...
    import urllib.parse
    encoded_name = urllib.parse.quote(filename_cn, safe='')
    header_value = f"attachment; filename=\"{filename_ascii}\"; filename*=UTF-8''{encoded_name}"
    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": header_value},
    )


@router.get("/export/teacher-stats")
async def export_teacher_stats_file(
    version_id: int | None = Depends(exportable_version),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """导出教师监考场次统计表（矩阵格式）

    - 不指定 version_id：导出所有已排考的考试对应的教师监考统计
    - 指定 version_id：仅支持当前已发布版本
    """
    excel_bytes = await export_teacher_stats_excel(db, version_id=version_id)
    today = datetime.now().strftime("%Y-%m-%d")
    filename_ascii = f"teacher_invigilation_stats_v{version_id}_{today}.xlsx" if version_id else f"teacher_invigilation_stats_{today}.xlsx"
    filename_cn = f"教师监考场次统计表_v{version_id}_{today}.xlsx" if version_id else f"教师监考场次统计表_{today}.xlsx"
    import urllib.parse
    encoded_name = urllib.parse.quote(filename_cn, safe='')
    header_value = f"attachment; filename=\"{filename_ascii}\"; filename*=UTF-8''{encoded_name}"
    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": header_value},
    )


# ============================================================
# JSON 导出
# ============================================================


@router.get("/export/json", response_model=dict)
async def export_json_file(
    version_id: int | None = Depends(exportable_version),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """JSON 导出排考结果

    - 不指定 version_id：导出所有已排考的考试
    - 指定 version_id：仅支持当前已发布版本
    """
    result = await export_json(db, version_id=version_id)
    return {"code": 0, "message": "success", "data": result}


# ============================================================
# SQL 导出
# ============================================================


@router.get("/export/sql")
async def export_sql_file(
    version_id: int | None = Depends(exportable_version),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """SQL 导出排考结果

    - 不指定 version_id：导出所有已排考的考试
    - 指定 version_id：仅支持当前已发布版本
    """
    sql_content = await export_sql(db, version_id=version_id)
    # 使用 ASCII 文件名 + RFC 5987 中文文件名
    filename_ascii = f"exam_schedule_v{version_id}.sql" if version_id else "exam_schedule.sql"
    filename_cn = f"排考结果_v{version_id}.sql" if version_id else "排考结果.sql"
    import urllib.parse
    encoded_name = urllib.parse.quote(filename_cn, safe='')
    header_value = f"attachment; filename=\"{filename_ascii}\"; filename*=UTF-8''{encoded_name}"
    return Response(
        content=sql_content.encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": header_value},
    )


# ============================================================
# Excel 模板下载
# ============================================================


@router.get("/templates/all-in-one")
async def download_all_in_one_template():
    """下载全量数据导入模板（多Sheet）"""
    excel_bytes = generate_all_in_one_template()
    return StreamingResponse(
        io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=all_in_one_template.xlsx"},
    )


@router.get("/templates/{entity}")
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


@router.post("/import-excel/{entity}", response_model=dict)
async def import_excel_endpoint(
    entity: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Excel 批量导入数据"""
    if not file.filename.endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式的 Excel 文件")

    file_bytes = await file.read()
    report = await import_excel(db, file_bytes, entity)
    await db.commit()
    return {"code": 0, **report.to_dict()}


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
            TimeSlot.id, TimeSlot.day_of_week, TimeSlot.slot_code,
            TimeSlot.start_time, TimeSlot.end_time,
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


@router.post("/import-excel-all", response_model=dict)
async def import_excel_all_endpoint(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """全量数据级联导入（单文件多Sheet）"""
    if not file.filename.endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式的 Excel 文件")

    file_bytes = await file.read()
    result = await import_all_in_one(db, file_bytes)
    await db.commit()
    return {"code": 0, "message": result["overall_summary"], "data": result}


# ============================================================
# 一键清除基础数据
# ============================================================


class ClearDataRequest(BaseModel):
    confirm: StrictBool = False
    preserve_audit_logs: StrictBool = True


@router.post("/clear-data", response_model=dict)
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
