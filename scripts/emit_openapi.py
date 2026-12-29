"""仅从路由生成 OpenAPI，不读本机数据库、配置文件或访问凭据。"""

import json
import os
import sys


def main():
    for key in list(os.environ):
        if key.startswith("SCHEDULER_"):
            del os.environ[key]
    os.environ["SCHEDULER_DATABASE_URL"] = "postgresql+asyncpg://test@127.0.0.1:1/test"
    os.environ["USE_DEEPSEEK"] = "false"
    os.environ["DEEPSEEK_API_KEY"] = ""
    from app.config import AISettings, Settings

    for cls in (Settings, AISettings):
        cls.model_config["env_file"] = None
    from app.main import app

    json.dump(app.openapi(), sys.stdout, sort_keys=True)


if __name__ == "__main__":
    main()
