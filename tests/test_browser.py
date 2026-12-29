"""通过本地浏览器和临时 SQLite 数据库验收两套页面。只在提供测试构建时执行。"""

import asyncio
import json
import os
import socket
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import get_db
from app.main import app
from app.models import Base
from app.services.time_slot_templates import init_time_slots_sync
from tests.io_sample import sample_workbook

DIST = os.getenv("SCHEDULER_TEST_WEB_DIST")
ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not DIST, reason="需提供测试用 React 构建及 Chromium 浏览器")


@pytest.mark.parametrize("frontend", ["static", "react"])
async def test_browser_workflow(frontend, access_codes, monkeypatch, tmp_path):
    dist = Path(DIST).resolve(strict=True)
    assert (dist / "index.html").is_file()
    for name in ("good", "bad"):
        (tmp_path / f"{name}.xlsx").write_bytes(sample_workbook(invalid=name == "bad"))

    engine = create_async_engine("sqlite+aiosqlite:///" + (tmp_path / "test.db").as_posix())

    @event.listens_for(engine.sync_engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)

    async def test_db():
        async with sessions.begin() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, test_db)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with sessions.begin() as db:
        await db.run_sync(init_time_slots_sync)

    web = FastAPI()
    web.mount("/assets", StaticFiles(directory=dist / "assets"))
    web.mount("/images", StaticFiles(directory=dist / "images"))

    async def react():
        return FileResponse(dist / "index.html")

    for page in ("dashboard", "base-data", "scheduler", "results", "import-export", "audit-logs"):
        web.add_api_route("/" + page, react, methods=["GET"])
    web.mount("/", app)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(web, log_level="error", access_log=False))
        serving = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if serving.done():
                        await serving
                    await asyncio.sleep(0.02)
            runner = await asyncio.create_subprocess_exec(
                "node",
                "scripts/browser-flow.mjs",
                cwd=ROOT / "app_react",
                stdin=asyncio.subprocess.PIPE,
            )
            # 临时账号通过管道传递，不出现在命令行或构建产物中。
            payload = json.dumps([origin, frontend, access_codes["admin"], str(tmp_path)])
            try:
                await asyncio.wait_for(runner.communicate(payload.encode()), timeout=120)
            finally:
                if runner.returncode is None:
                    runner.kill()
                    await runner.wait()
            assert runner.returncode == 0
        finally:
            server.should_exit = True
            await serving
            await engine.dispose()
