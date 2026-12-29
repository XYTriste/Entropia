"""业务回归共用真实入队与查询接口。需要完整结果的旧用例显式执行一次后台处理。"""

from httpx import AsyncClient

from app.services.schedule_worker import run_once


async def solve_in_test(engine, arguments, progress):
    """小样例免去每例启动 OR-Tools 子进程的开销。进程隔离另有专项与浏览器测试。"""
    return engine.run(**arguments)


class TaskClient(AsyncClient):
    def __init__(self, *args, sessions, **kwargs):
        self.sessions = sessions
        super().__init__(*args, **kwargs)

    async def generate(self, body):
        response = await self.post("/api/scheduler/run", json=body)
        assert response.status_code == 202, response.text
        job = response.json()["data"]
        if job["status"] == "pending":
            assert await run_once(self.sessions, solver=solve_in_test)
        return await self.get("/api/scheduler/status/" + job["job_id"])
