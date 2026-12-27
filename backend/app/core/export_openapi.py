"""Экспорт контракта без запуска HTTP-сервера и подключения к БД."""

import json
from pathlib import Path

from backend.app.core.config import Settings
from backend.app.main import create_app


def main():
    root = Path(__file__).resolve().parents[3]
    schema = create_app(
        Settings(app_env="production", dev_auth=False, session_secret="openapi-export-only-" * 2)
    ).openapi()
    (root / "docs/openapi.json").write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
