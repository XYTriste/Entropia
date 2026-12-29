"""基础数据列表共用的分页和统计查询。"""

from sqlalchemy import func
from sqlalchemy.orm import raiseload


async def read_page(db, query, order_by, skip, limit, unpaged, **aggregates):
    """先统计完整筛选结果，再按唯一编号取页。禁止模型默认的级联预加载。"""
    counts = query.with_only_columns(
        func.count(), *aggregates.values(), maintain_column_froms=True
    )
    total, *values = (await db.execute(counts)).one()
    stats = dict(zip(aggregates, values, strict=True))
    if not unpaged:
        query = query.offset(skip).limit(limit)
    # 每个路由只显式加载本页要展示的关联，避免从班级继续读出全班学生。
    items = (await db.scalars(query.options(raiseload("*")).order_by(order_by))).all()
    return total, stats, items
