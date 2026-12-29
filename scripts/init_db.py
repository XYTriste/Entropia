#!/usr/bin/env python3
"""升级考试排考数据库并补齐时段模板。旧库首次接管请先用 --check 只读核查。"""

import argparse
import sys
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Enum, create_engine, inspect
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from app.db_url import database_url
from app.models import Base
from app.services.time_slot_templates import init_time_slots_sync

DATE_REVISION = "6884e3d3c637"
AB_REVISION = "a3957421712f"
PERIOD_REVISION = "7e1f43d88b20"
TASK_REVISION = "3c93963b39ea"

# 仅当整组表和字段均不存在时，才允许按新增批次之前的结构比对。
PERIOD_COLUMNS = {
    "time_slots": {"period_id"},
    "schedule_versions": {
        "period_id",
        "parent_version_id",
        "base_revision",
        "operator",
        "reason",
        "kind",
        "inputs_snapshot",
    },
}


def migration_config(connection: Connection) -> Config:
    """使用调用方事务，确保检查、迁移与插入模板只作用于同一个库。"""
    config = Config()
    config.set_main_option("script_location", str(ROOT / "migrations").replace("%", "%%"))
    config.attributes["connection"] = connection
    return config


def legacy_revision(connection: Connection) -> str:
    """仅识别四个已知 create_all 结构。未知结构不猜测版本。"""
    # ORM 随版本变化，出现后续迁移时需要为新结构显式更新接管规则。
    if (
        ScriptDirectory.from_config(migration_config(connection)).get_current_head()
        != TASK_REVISION
    ):
        raise RuntimeError("接管规则与项目迁移版本不一致，需人工核对。")

    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    has_periods = "exam_periods" in tables
    has_tasks = "schedule_tasks" in tables
    if has_tasks != ("schedule_task_requests" in tables):
        raise RuntimeError("排考任务表与请求记录表不一致，拒绝接管部分升级的数据库。")
    if not has_periods:
        if has_tasks:
            raise RuntimeError("有排考任务表但缺少批次表，拒绝接管部分升级的数据库。")
        for table, columns in PERIOD_COLUMNS.items():
            if table in tables and columns.intersection(
                c["name"] for c in inspector.get_columns(table)
            ):
                raise RuntimeError("批次表和版本字段不一致，拒绝接管部分升级的数据库。")

    # 只忽略旧修订中尚未引入的整张表。已存在但不完整的任务表必须比对并拒绝。
    absent = {"exam_periods", "schedule_tasks", "schedule_task_requests"} - tables

    def include_object(obj, name, type_, reflected, compare_to):
        # 保留实际存在的所有对象，包括历史库中意外增加的外键、索引和表。
        if reflected:
            return True
        if type_ == "table":
            return name not in absent
        if has_periods:
            return True
        if type_ == "column":
            return name not in PERIOD_COLUMNS.get(obj.table.name, ())
        if type_ in ("index", "foreign_key_constraint"):
            return not set(obj.columns.keys()).intersection(PERIOD_COLUMNS.get(obj.table.name, ()))
        return True

    context = MigrationContext.configure(
        connection, opts={"compare_type": True, "include_object": include_object}
    )
    diffs = compare_metadata(context, Base.metadata)
    missing = set()
    for diff in diffs:
        if isinstance(diff, tuple) and diff[0] == "add_column":
            missing.add((diff[2], diff[3].name))
        else:
            raise RuntimeError("已有库与已知结构不一致，请核对列、索引、约束及表定义。")

    if not missing and has_tasks:
        candidate = TASK_REVISION
    elif not missing:
        candidate = PERIOD_REVISION if has_periods else AB_REVISION
    elif not has_periods and missing == {
        ("schedule_configs", "ab_major_preference"),
        ("schedule_configs", "ab_major_tolerance"),
    }:
        candidate = DATE_REVISION
    else:
        raise RuntimeError("发现未知的缺失列，拒绝接管。请在恢复副本中核对历史结构。")

    # Alembic 自动比较不能完整覆盖主键与 PostgreSQL 枚举值。
    for table in Base.metadata.sorted_tables:
        if table.name in absent:
            continue
        pk = inspector.get_pk_constraint(table.name)["constrained_columns"]
        if pk != list(table.primary_key.columns.keys()):
            raise RuntimeError(f"{table.name} 主键不匹配，拒绝接管。")
        if connection.dialect.name == "postgresql":
            types = {col["name"]: col["type"] for col in inspector.get_columns(table.name)}
            for col in table.columns:
                if isinstance(col.type, Enum):
                    actual = types[col.name]
                    if not isinstance(actual, Enum) or (actual.name, actual.enums) != (
                        col.type.name,
                        col.type.enums,
                    ):
                        raise RuntimeError(f"{table.name}.{col.name} 枚举不匹配，拒绝接管。")

    return candidate


def initialize(connection: Connection, *, check: bool = False, adopt: str | None = None) -> str:
    """调用方提供事务。无版本旧库只有在明确指定且结构吻合时才会登记版本。"""
    config = migration_config(connection)
    heads = MigrationContext.configure(connection).get_current_heads()
    tables = set(inspect(connection).get_table_names()) - {"alembic_version"}
    if heads:
        if adopt:
            raise RuntimeError("已有迁移版本，不能重复接管。")
        if check:
            return "当前 Alembic 版本 " + ", ".join(heads)
    elif tables:
        candidate = legacy_revision(connection)
        hint = f"无版本旧库，结构匹配 {candidate}。核对备份后可使用 --adopt {candidate}。"
        if check:
            return hint
        if adopt != candidate:
            raise RuntimeError(hint)
        command.stamp(config, candidate)
    elif adopt:
        raise RuntimeError("空库不需要接管。")
    elif check:
        return "空库，可执行初始化。"

    command.upgrade(config, "head")
    with Session(bind=connection) as session, session.begin():
        count = init_time_slots_sync(session)
    return f"数据库迁移完成，补齐 {count} 条模板，共 20 条。"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="只读检查数据库版本")
    group.add_argument(
        "--adopt",
        choices=(DATE_REVISION, AB_REVISION, PERIOD_REVISION, TASK_REVISION),
        help="核对并接管旧库",
    )
    args = parser.parse_args()
    try:
        engine = create_engine(database_url())
        with engine.begin() as connection:
            message = initialize(connection, check=args.check, adopt=args.adopt)
        print(message)
    except RuntimeError as exc:
        parser.exit(1, f"初始化中止。{exc}\n")


if __name__ == "__main__":
    main()
