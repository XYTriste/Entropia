"""排考队列入参，同时用于后台读取持久化请求。"""

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ScheduleRunRequest(BaseModel):
    """运行排考引擎请求"""

    model_config = ConfigDict(extra="forbid")
    request_key: str | None = Field(
        None, pattern=r"^[A-Za-z0-9_.-]{1,80}$", description="同一提交重试时沿用的请求编号"
    )
    period_id: int | None = Field(None, ge=1)
    course_ids: list[int] | None = Field(None, description="指定排考的课程ID列表 (None=全部)")
    strategy: Literal["full", "public_only", "major_only"] = Field(
        "full", description="策略: full / public_only / major_only"
    )
    fixed_teachers_per_room: int | None = Field(
        None, ge=1, le=2, description="每教室固定监考人数 (None=使用数据库配置)"
    )
    enable_max_days_constraint: bool | None = Field(
        None, description="是否启用最大监考天数约束 (None=使用数据库配置)"
    )
    enable_day_continuity_constraint: bool | None = Field(
        None, description="是否启用日期连续性约束 (None=使用数据库配置)"
    )
    max_days: int | None = Field(
        None, ge=1, le=5, description="最大监考天数上限 (None=使用数据库配置或引擎自动计算)"
    )
    exam_start_date: Optional[date] = Field(None, description="考试起始日期 (None=使用数据库配置)")
    exam_weeks: Optional[int] = Field(
        None, ge=1, le=4, description="考试周数 (None=使用数据库配置)"
    )
