"""使用与网页相同的本地应用、账号权限及审计流程导出 Excel，不需要启动 HTTP 服务。"""

import argparse
import asyncio
import getpass
import os
from pathlib import Path

from httpx import ASGITransport, AsyncClient, HTTPStatusError


async def download_excel(account: str, token: str, version_id: int | None) -> bytes:
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
        auth=(account, token),
    ) as client:
        response = await client.get(
            "/api/import-export/export/excel",
            params={"version_id": version_id} if version_id is not None else {},
        )
        response.raise_for_status()
        return response.content


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", default=os.getenv("SCHEDULER_EXPORT_ACCOUNT"), help="导出账号")
    parser.add_argument("--version-id", type=int, help="指定版本编号，省略时读取现行考表")
    parser.add_argument("--output", type=Path, help="保存到新的 .xlsx 文件")
    args = parser.parse_args()
    if args.version_id is not None and not 1 <= args.version_id <= 2147483647:
        parser.error("请输入有效版本编号")
    suffix = f"_v{args.version_id}" if args.version_id else ""
    output = (
        args.output or Path(__file__).parent / "output_results" / f"schedule_result{suffix}.xlsx"
    )
    if output.suffix.lower() != ".xlsx" or output.exists():
        parser.error("请指定尚不存在的 .xlsx 文件，保留已有报表")
    account = args.account or input("导出账号 ").strip()
    token = os.getenv("SCHEDULER_EXPORT_TOKEN") or getpass.getpass("访问码 ")
    try:
        content = asyncio.run(download_excel(account, token, args.version_id))
    except HTTPStatusError as exc:
        parser.error(f"导出失败（HTTP {exc.response.status_code}），请核对账号、权限与版本明细")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(content)
    print(f"已保存报表 {output}")


if __name__ == "__main__":
    main()
