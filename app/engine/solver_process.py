"""在独立进程中运行 CPU 密集型求解。子进程只处理引擎对象，不持有数据库连接。"""

import asyncio
import multiprocessing
from time import monotonic


def _solve(sender, engine, arguments):
    try:
        result = engine.run(**arguments, progress=lambda p, text: sender.send((p, text)))
        sender.send((None, result))
    finally:
        sender.close()


def _stop(process):
    if process.is_alive():
        process.terminate()
        process.join(timeout=1)
    if process.is_alive():
        process.kill()
    process.join()
    process.close()


async def solve_isolated(engine, arguments, progress):
    """即使求解器正在执行原生代码，父进程也能检查取消和超时，回收求解进程。"""
    ctx = multiprocessing.get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    process = ctx.Process(target=_solve, args=(writer, engine, arguments), daemon=True)
    try:
        process.start()
        writer.close()
        checked = monotonic()
        while True:
            if reader.poll():
                percent, data = await asyncio.to_thread(reader.recv)
                if percent is None:
                    return data
                await progress(percent, data)
                checked = monotonic()
            elif not process.is_alive():
                if not reader.poll():
                    raise RuntimeError("排考进程意外退出")
            else:
                if monotonic() - checked >= 0.5:
                    await progress()
                    checked = monotonic()
                await asyncio.sleep(0.05)
    finally:
        writer.close()
        if process.pid is not None:
            await asyncio.to_thread(_stop, process)
        reader.close()
