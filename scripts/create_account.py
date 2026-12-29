"""离线生成单人访问码和配置项，不读取或改写已有 .env。"""

import argparse
import hashlib
import json
import secrets
import sys
from pathlib import Path
from typing import get_args

from pydantic import TypeAdapter, ValidationError

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Account, AccountName, Role


def issue_account(name: str, role: Role) -> tuple[str, dict[str, Account]]:
    name = TypeAdapter(AccountName).validate_python(name)
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode()).hexdigest()
    return token, {name: Account(role=role, token_sha256=digest)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="1–50 位英文字母、数字、下划线、点或短横线")
    parser.add_argument("role", choices=get_args(Role))
    args = parser.parse_args()
    try:
        token, accounts = issue_account(args.name, args.role)
    except ValidationError:
        parser.error("账号名只允许 1–50 位英文字母、数字、下划线、点或短横线。")
    config = json.dumps({key: value.model_dump() for key, value in accounts.items()})
    print("请将访问码单独交给本人。登录时使用账号名和访问码。")
    print(f"账号 {args.name}    访问码 {token}")
    print("首次使用将下一行写入 .env。已有账号时只合并对象中的新条目。")
    print(f"SCHEDULER_ACCOUNTS='{config}'")


if __name__ == "__main__":
    main()
