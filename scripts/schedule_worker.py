"""在项目根目录执行 python -m scripts.schedule_worker，持续处理数据库中的排考任务。"""

import argparse
import asyncio
import logging
import signal


async def main(once):
    from app.database import AsyncSessionLocal, async_engine
    from app.services.schedule_worker import run_once, serve

    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    try:
        loop.add_signal_handler(signal.SIGTERM, task.cancel)
    except NotImplementedError:  # Windows 终端仍可使用 Ctrl+C。
        pass
    try:
        logging.info("排考后台进程已启动")
        if once:
            handled = await run_once(AsyncSessionLocal)
            logging.info("已处理一条任务" if handled else "队列为空")
        else:
            await serve(AsyncSessionLocal)
    finally:
        await async_engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="处理至多一条待排任务后退出")
    try:
        asyncio.run(main(parser.parse_args().once))
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
