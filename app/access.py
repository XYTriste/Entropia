"""按已匹配的 API 路由鉴权，在业务代码运行前保护现行考表。"""

import hashlib
import inspect
import logging
import secrets
from collections.abc import Callable
from datetime import datetime
from functools import wraps
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import Role, get_settings
from app.database import get_db
from app.models import AuditLog, ExamPeriod
from app.models.base import CN_TZ
from app.services.data_guard import has_active_schedule, lock_schedule_inputs

logger = logging.getLogger("uvicorn.error.access_control")
basic = HTTPBasic(realm="Entropia", auto_error=False)
Permission = Literal["read", "write", "export", "admin"]
PERMISSIONS: dict[Role, frozenset[Permission]] = {
    "viewer": frozenset({"read"}),
    "operator": frozenset({"read", "write"}),
    "exporter": frozenset({"read", "export"}),
    "admin": frozenset({"read", "write", "export", "admin"}),
}
ADMIN_PATHS = (
    "/api/audit-logs/",
    "/api/chat/",
    "/api/import-export/batch-delete/",
    "/api/import-export/clear-data",
    "/api/import-export/init-time-slots",
    "/api/scheduler/apply/",
    "/api/scheduler/rollback/",
)


class Identity(BaseModel):
    name: str
    role: Role


def permission_for(method: str, path: str) -> Permission:
    """使用路由模板，不依据客户端传入的原始路径、操作人或角色。"""
    if method == "POST" and path.startswith(("/api/adjustments/", "/api/transfer/")):
        return "admin"
    if method == "DELETE" or path.startswith(ADMIN_PATHS):
        return "admin"
    if path.startswith("/api/import-export/export/"):
        return "export"
    if method in ("GET", "HEAD"):
        return "read"
    if method in ("POST", "PUT", "PATCH"):
        return "write"
    return "admin"


def check_origin(request: Request) -> None:
    """浏览器可能自动携带 Basic 凭据，拒绝未获允许的跨站请求。"""
    origin = request.headers.get("origin")
    if origin:
        allowed = {str(request.base_url).rstrip("/"), *get_settings().CORS_ORIGINS}
        if origin in {"null", "*"} or origin not in allowed:
            raise HTTPException(403, "不允许该请求来源。")
    elif request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "不允许跨站请求。")


async def authorize(
    request: Request,
    credentials: HTTPBasicCredentials | None = Depends(basic),
    db: AsyncSession = Depends(get_db),
) -> Identity:
    check_origin(request)
    accounts = get_settings().ACCOUNTS
    if not accounts:
        raise HTTPException(503, "尚未配置访问账号，请管理员按部署手册完成设置。")
    account = accounts.get(credentials.username) if credentials else None
    supplied = hashlib.sha256(credentials.password.encode() if credentials else b"").hexdigest()
    expected = account.token_sha256 if account else "0" * 64
    if not secrets.compare_digest(supplied, expected) or account is None or credentials is None:
        raise HTTPException(
            401, "需要有效的账号和访问码。", headers={"WWW-Authenticate": 'Basic realm="Entropia"'}
        )

    identity = Identity(name=credentials.username, role=account.role)
    request.state.operator = identity.name
    path = request.scope["route"].path
    permission = permission_for(request.method, path)
    if permission not in PERMISSIONS[identity.role]:
        raise HTTPException(403, "当前账号没有执行此操作的权限。")

    db.info["operator"] = identity.name
    return identity


class BusinessRouter(APIRouter):
    """在通过 FastAPI 参数校验后，随数据库写入或导出记录操作者。"""

    def add_api_route(self, path: str, endpoint: Callable[..., Any], **kwargs: Any) -> None:
        methods = set(kwargs.get("methods") or ["GET"])
        exporting = path.startswith("/api/import-export/export/")
        if path.startswith(
            (
                "/api/scheduler/run",
                "/api/scheduler/cancel/",
                "/api/scheduler/apply/",
                "/api/scheduler/rollback/",
                "/api/adjustments/",
                "/api/transfer/",
            )
        ):
            # 排考任务与版本切换自行在同一事务记录操作人及对象。幂等重试不重复写入。
            return super().add_api_route(path, endpoint, **kwargs)
        if not exporting and methods <= {"GET", "HEAD"}:
            return super().add_api_route(path, endpoint, **kwargs)

        signature = inspect.signature(endpoint, eval_str=True)
        if "db" not in signature.parameters:
            # 流式聊天没有数据库会话，仅记录访问结果，不记录聊天内容。
            return super().add_api_route(path, endpoint, **kwargs)

        @wraps(endpoint)
        async def audited(**params: Any) -> Any:
            db = params["db"]
            importing = path.startswith("/api/import-export/import")
            if importing:
                # 预检、整批退回不属于已完成的写入，不占用审计编号。
                result = await endpoint(**params)
                if not result["data"]["committed"]:
                    return result
            # 只取已通过参数验证的数字标识，避免记录个人数据或凭据。
            target = next(
                (
                    value
                    for key, value in params.items()
                    if key.endswith("_id") and type(value) is int and 0 < value <= 2147483647
                ),
                0,
            )
            if exporting and not target:
                # 导出依赖已持有共享锁，未指定版本也能追溯下载当时的生效版本。
                target = (
                    await db.scalar(
                        select(ExamPeriod.active_version_id).where(
                            ExamPeriod.active_version_id.is_not(None)
                        )
                    )
                    or 0
                )
            db.add(
                AuditLog(
                    action="export_data" if exporting else "api_write",
                    entity_type="api",
                    entity_id=target,
                    reason=f"{','.join(sorted(methods))} {path}",
                    operator=db.info["operator"],
                    created_at=datetime.now(CN_TZ),
                )
            )
            return result if importing else await endpoint(**params)

        # 保留原始端点参数及已解析的类型，供依赖注入和 OpenAPI 使用。
        audited.__signature__ = signature
        super().add_api_route(path, audited, **kwargs)


async def require_managed_schedule(request: Request, db: AsyncSession = Depends(get_db)) -> None:
    """历史实表只有完成核对并纳入版本管理后才允许调整。"""
    path = request.scope["route"].path
    if request.method not in ("GET", "HEAD") and path.startswith(
        ("/api/adjustments/", "/api/transfer/")
    ):
        if not await db.scalar(
            select(ExamPeriod.active_version_id).where(ExamPeriod.active_version_id.is_not(None))
        ):
            raise HTTPException(409, "没有已核验的现行版本，禁止修改或撤销。")


async def protect_current_schedule(request: Request, db: AsyncSession = Depends(get_db)) -> None:
    """冻结会改动现行安排的写入口。时段、删除、清空和版本另有更严格的专用检查。"""
    path = request.scope["route"].path
    if request.method == "GET" and path.startswith(
        (
            "/api/exams/",
            "/api/kpi/",
            "/api/teachers/",
            "/api/scheduler/versions",
            "/api/scheduler/status/",
            "/api/scheduler/latest",
            "/api/time-slots/",
        )
    ):
        # 防止一次多表查询中途切换正式版本。
        await lock_schedule_inputs(db)
    if request.method not in ("POST", "PUT", "PATCH"):
        return
    if path.startswith(
        (
            "/api/teachers/",
            "/api/classes/",
            "/api/classrooms/",
            "/api/students/",
            "/api/courses/",
            "/api/majors/",
            "/api/import-export/import",
        )
    ):
        # 导入重新检查跨表引用与重名后再成批写入，期间不能并发改动基础资料。
        await lock_schedule_inputs(db, exclusive=path.startswith("/api/import-export/import"))
        if await has_active_schedule(db):
            raise HTTPException(409, "已有考表、巡考或已发布版本，暂不允许修改基础资料或导入。")


class AccessLogMiddleware:
    """使用路由模板记录请求结果。敏感响应包括下载文件均禁止缓存。"""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or not scope["path"].startswith("/api/")
            or scope["path"] == "/api/health"
        ):
            await self.app(scope, receive, send)
            return
        status = 500

        async def send_private(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["Cache-Control"] = "private, no-store"
            await send(message)

        try:
            await self.app(scope, receive, send_private)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            operator = scope.get("state", {}).get("operator", "anonymous")
            logger.info(
                "operator=%s method=%s route=%s status=%s", operator, scope["method"], route, status
            )
