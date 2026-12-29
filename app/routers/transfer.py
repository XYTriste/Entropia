"""兼容已有 /transfer 请求路径，与 /adjustments 共用同一版次和撤销机制。"""

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from app.models import ScheduleVersion
from app.routers.adjustments import (
    Database,
    UndoRequest,
    teacher_batch_transfer_endpoint,
    teacher_swap_endpoint,
    teacher_transfer_endpoint,
    undo_last_endpoint,
)

router = APIRouter()
router.add_api_route("/swap", teacher_swap_endpoint, methods=["POST"])
router.add_api_route("/transfer", teacher_transfer_endpoint, methods=["POST"])
router.add_api_route("/batch", teacher_batch_transfer_endpoint, methods=["POST"])


@router.get("/history")
async def get_transfer_history(
    db: Database,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    period_id: int | None = Query(None, gt=0),
):
    """按考试批次查询已持久化的调整版本，包括已经被撤销或取代的版本。"""
    criteria = [ScheduleVersion.kind.startswith("adjust:")]
    if period_id is not None:
        criteria.append(ScheduleVersion.period_id == period_id)
    total = await db.scalar(select(func.count()).select_from(ScheduleVersion).where(*criteria))
    rows = await db.execute(
        select(
            ScheduleVersion.id,
            ScheduleVersion.kind,
            ScheduleVersion.operator,
            ScheduleVersion.reason,
            ScheduleVersion.period_id,
            ScheduleVersion.parent_version_id,
            ScheduleVersion.base_revision,
            ScheduleVersion.created_at,
        )
        .where(*criteria)
        .order_by(ScheduleVersion.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [
        {
            "operation_id": v.id,
            "version_id": v.id,
            "parent_version_id": v.parent_version_id,
            "kind": v.kind,
            "period_id": v.period_id,
            "reason": v.reason,
            "operator": v.operator,
            "revision": v.base_revision + 1,
            "created_at": v.created_at.isoformat(),
        }
        for v in rows
    ]
    return {
        "code": 0,
        "message": "success",
        "data": {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size,
        },
    }


@router.post("/undo/{operation_id}")
async def undo_transfer(
    operation_id: int,
    db: Database,
    req: UndoRequest | None = None,
    expected_revision: int | None = Query(None, ge=0),
):
    """旧路径允许通过查询参数传修订号，操作编号必须匹配当前活动版本。"""
    if operation_id < 1:
        raise HTTPException(422, "操作编号必须为正整数")
    if req is None:
        if expected_revision is None:
            raise HTTPException(422, "必须提供 expected_revision")
        req = UndoRequest(expected_revision=expected_revision)
    if (
        expected_revision is not None and req.expected_revision != expected_revision
    ) or req.operation_id not in (None, operation_id):
        raise HTTPException(422, "请求中的修订号或操作编号不一致")
    return await undo_last_endpoint(req.model_copy(update={"operation_id": operation_id}), db)
