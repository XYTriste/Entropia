"""检查数据库连接配置的来源、目标及敏感字段处理。所有用例均不连接数据库。"""

from io import StringIO

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

from app import db_url
from app.config import AISettings, get_settings


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch, tmp_path):
    """不读取开发者已有数据库配置。"""
    for key in (
        db_url.HOST,
        db_url.PORT,
        db_url.SYNC,
        db_url.ASYNC,
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(db_url, "ENV_FILE", tmp_path / ".env")


def test_process_async_overrides_both_file_urls(monkeypatch):
    db_url.ENV_FILE.write_text(
        f"{db_url.SYNC}=postgresql://file@localhost/old\n"
        f"{db_url.ASYNC}=postgresql+asyncpg://file@localhost/old\n",
        encoding="utf-8",
    )
    assert db_url.database_url().database == "old"
    monkeypatch.setenv(db_url.ASYNC, "postgresql+asyncpg://env@localhost/chosen")
    assert db_url.database_url() == make_url("postgresql://env@localhost/chosen")
    assert db_url.database_url(async_driver=True).database == "chosen"


def test_single_sync_url_can_supply_async_driver(monkeypatch):
    monkeypatch.setenv(db_url.SYNC, "postgresql://tester:pass%40word@localhost/demo")
    url = db_url.database_url(async_driver=True)
    assert (url.drivername, url.username, url.password) == (
        "postgresql+asyncpg",
        "tester",
        "pass@word",
    )


def test_explicit_drivers_use_same_target_and_keep_separate_accounts(monkeypatch):
    monkeypatch.setenv(db_url.SYNC, "postgresql://migrate@localhost:5432/demo")
    monkeypatch.setenv(db_url.ASYNC, "postgresql+asyncpg://api@localhost/demo")
    assert db_url.database_url().username == "migrate"
    assert db_url.database_url(async_driver=True).username == "api"


def test_compose_fields_override_host_urls_and_keep_password(monkeypatch):
    secret = "Example@:P#/?%+ 密码"
    monkeypatch.setenv(db_url.HOST, "db")
    monkeypatch.setenv(db_url.PORT, "5433")
    monkeypatch.setenv("POSTGRES_USER", "teacher")
    monkeypatch.setenv("POSTGRES_PASSWORD", secret)
    monkeypatch.setenv("POSTGRES_DB", "exams")
    monkeypatch.setenv(db_url.SYNC, "postgresql://host@localhost/old")
    for async_driver, name in [(False, "postgresql"), (True, "postgresql+asyncpg")]:
        url = db_url.database_url(async_driver=async_driver)
        assert (url.drivername, url.host, url.port, url.database) == (name, "db", 5433, "exams")
        assert url.username == "teacher"
        assert make_url(url.render_as_string(hide_password=False)).password == secret
        assert secret not in str(url)


def test_incomplete_compose_config_never_falls_back_to_dotenv(monkeypatch):
    db_url.ENV_FILE.write_text(
        f"{db_url.SYNC}=postgresql://local@localhost/old\n", encoding="utf-8"
    )
    monkeypatch.setenv(db_url.HOST, "db")
    with pytest.raises(RuntimeError, match="POSTGRES_USER"):
        db_url.database_url()


@pytest.mark.parametrize("other", ["elsewhere/demo", "localhost:5433/demo", "localhost/other"])
def test_conflicting_targets_do_not_echo_credentials(monkeypatch, other):
    monkeypatch.setenv(db_url.SYNC, "postgresql://user:secret@localhost/demo")
    monkeypatch.setenv(db_url.ASYNC, f"postgresql+asyncpg://user:secret@{other}")
    with pytest.raises(RuntimeError, match="相同数据库") as exc:
        db_url.database_url()
    assert "secret" not in str(exc.value)


def test_invalid_url_does_not_echo_input(monkeypatch):
    monkeypatch.setenv(db_url.SYNC, "postgresql://user:secret@localhost:bad_port/demo")
    with pytest.raises(RuntimeError, match="有效的数据库地址") as exc:
        db_url.database_url()
    assert "secret" not in str(exc.value)


def test_alembic_offline_needs_no_config_but_online_refuses_missing_database():
    config = Config(output_buffer=StringIO())
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "head", sql=True)
    assert "CREATE TYPE classroom_type_enum" in config.output_buffer.getvalue()
    with pytest.raises(RuntimeError, match="缺少数据库配置"):
        command.current(config)


def test_api_uses_same_target_as_migrations_and_hides_secrets(monkeypatch):
    monkeypatch.setenv(db_url.HOST, "testhost")
    monkeypatch.setenv("POSTGRES_USER", "testuser")
    monkeypatch.setenv("POSTGRES_PASSWORD", "example@%/pass")
    monkeypatch.setenv("POSTGRES_DB", "exams")
    monkeypatch.setenv("SCHEDULER_SECRET_KEY", "example-secret")
    settings = get_settings.__wrapped__()
    assert make_url(settings.DATABASE_SYNC_URL) == db_url.database_url()
    assert make_url(settings.DATABASE_URL) == db_url.database_url(async_driver=True)
    for field in ("DATABASE_URL", "DATABASE_SYNC_URL", "SECRET_KEY"):
        assert field not in repr(settings)


def test_ai_config_does_not_set_database_environment(monkeypatch):
    import os

    monkeypatch.delenv("USE_DEEPSEEK", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    db_url.ENV_FILE.write_text(
        "SCHEDULER_DATABASE_HOST=other\nUSE_DEEPSEEK=false\nDEEPSEEK_API_KEY=example\n",
        encoding="utf-8",
    )
    settings = AISettings(_env_file=db_url.ENV_FILE)
    assert not settings.USE_DEEPSEEK
    assert settings.DEEPSEEK_API_KEY == "example"
    assert "example" not in repr(settings)
    assert db_url.HOST not in os.environ
