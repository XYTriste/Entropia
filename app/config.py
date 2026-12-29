"""
考试排考系统 - 全局配置模块

使用 Pydantic Settings 管理环境变量配置，
数据库配置由 app.db_url 统一解析。
"""

from functools import lru_cache
from typing import Annotated, List, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.db_url import ENV_FILE, database_url


class AISettings(BaseSettings):
    """仅读取助手的配置，避免向进程环境写入 .env 里的数据库地址。"""

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")
    USE_DEEPSEEK: bool = False
    DEEPSEEK_API_KEY: str = Field(default="", repr=False)
    DEEPSEEK_MODEL: str = "deepseek-v4-flash"


@lru_cache
def get_ai_settings() -> AISettings:
    return AISettings()


AccountName = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,50}$")]
Role = Literal["viewer", "operator", "exporter", "admin"]


class Account(BaseModel):
    """每人单独签发随机访问码，只在服务端保存摘要。"""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)
    role: Role
    token_sha256: str = Field(pattern=r"^[0-9a-f]{64}$", repr=False)


class Settings(BaseSettings):
    """应用全局配置类"""

    model_config = SettingsConfigDict(
        env_prefix="SCHEDULER_",
        hide_input_in_errors=True,
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 应用基础配置
    APP_NAME: str = "ExamScheduler"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    DATABASE_URL: str = Field(repr=False)
    DATABASE_SYNC_URL: str = Field(repr=False)
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_POOL_RECYCLE: int = 3600
    DATABASE_ECHO: bool = False

    # CORS 配置
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",  # React/Vite 开发服务器
        "http://127.0.0.1:5173",
        "http://localhost:3000",  # Next.js / CRA 开发服务器
        "http://127.0.0.1:3000",
        "http://localhost:8080",  # 原生 JS 前端
        "http://127.0.0.1:8080",
    ]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: List[str] = ["*"]
    CORS_ALLOW_HEADERS: List[str] = ["*"]

    # 排考引擎配置
    SCHEDULER_MAX_SOLVE_TIME: int = 300  # 秒
    JOB_TIMEOUT_SECONDS: int = Field(300, ge=1, le=86400)
    JOB_QUEUE_TIMEOUT_SECONDS: int = Field(3600, ge=1, le=604800)
    SCHEDULER_LOG_SEARCH_PROGRESS: bool = False

    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    # 安全
    ACCOUNTS: dict[AccountName, Account] = Field(default_factory=dict, repr=False)
    SECRET_KEY: str = Field(default="", repr=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60


@lru_cache
def get_settings() -> Settings:
    """获取配置单例 (缓存避免重复读取环境变量)"""
    return Settings(
        DATABASE_URL=database_url(async_driver=True).render_as_string(hide_password=False),
        DATABASE_SYNC_URL=database_url().render_as_string(hide_password=False),
    )
