"""API、Alembic 和初始化脚本共用的数据库连接解析，不记录连接串。"""

import os
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
HOST = "SCHEDULER_DATABASE_HOST"
PORT = "SCHEDULER_DATABASE_PORT"
SYNC = "SCHEDULER_DATABASE_SYNC_URL"
ASYNC = "SCHEDULER_DATABASE_URL"


def _postgres_url(values: Mapping[str, str | None], async_driver: bool) -> URL:
    """容器按独立字段建连接，密码直接交给 SQLAlchemy，不拼接 URL。"""
    for key in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        if not values.get(key):
            raise RuntimeError(f"已配置 {HOST}，还需在同一配置来源中设置 {key}。")
    try:
        port = int(values.get(PORT) or "5432")
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise RuntimeError(f"{PORT} 必须是 1 到 65535 之间的整数。") from None
    return URL.create(
        "postgresql+asyncpg" if async_driver else "postgresql",
        host=values[HOST],
        port=port,
        username=values["POSTGRES_USER"],
        password=values["POSTGRES_PASSWORD"],
        database=values["POSTGRES_DB"],
    )


def _parse(key: str, raw: str) -> URL:
    try:
        url = make_url(raw)
    except (ArgumentError, ValueError):
        raise RuntimeError(f"{key} 不是有效的数据库地址。") from None
    if url.get_backend_name() not in {"postgresql", "sqlite"}:
        raise RuntimeError(f"{key} 需要 PostgreSQL 地址，测试时也可用 SQLite。")
    return url


def _target(url: URL) -> tuple:
    backend = url.get_backend_name()
    port = url.port or (5432 if backend == "postgresql" else None)
    return backend, url.host, port, url.database


def database_url(*, async_driver: bool = False) -> URL:
    """优先使用进程环境，进程没有连接配置时再读项目 .env，不跨来源搭配两个地址。"""
    values: Mapping[str, str | None] = os.environ
    if not any(values.get(key) for key in (HOST, SYNC, ASYNC)):
        values = dotenv_values(ENV_FILE, encoding="utf-8")
    if values.get(HOST):
        return _postgres_url(values, async_driver)

    urls = {key: _parse(key, value) for key in (SYNC, ASYNC) if (value := values.get(key))}
    if not urls:
        raise RuntimeError(f"缺少数据库配置，请设置 {SYNC}、{ASYNC} 或容器数据库字段。")
    if len(urls) == 2 and _target(urls[SYNC]) != _target(urls[ASYNC]):
        raise RuntimeError(f"{SYNC} 与 {ASYNC} 必须指向相同数据库。")

    url = urls.get(ASYNC if async_driver else SYNC) or next(iter(urls.values()))
    if url.get_backend_name() == "sqlite":
        return url.set(drivername="sqlite+aiosqlite" if async_driver else "sqlite")
    return url.set(drivername="postgresql+asyncpg" if async_driver else "postgresql")
