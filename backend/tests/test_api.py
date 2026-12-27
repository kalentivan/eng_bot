"""Сквозные сценарии на SQLite, а при TEST_DATABASE_URL — на PostgreSQL."""

import asyncio
import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.persistence import create_container
from backend.app.core.seed import seed
from backend.app.main import create_app

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(ROOT / "alembic.ini"))
    # Интеграционный тест предполагает отдельную тестовую БД (не production).
    command.upgrade(config, "head")

    async def import_content():
        container = create_container(url)
        try:
            assert await seed(container, ROOT / "content") == (16, 112)
            assert await seed(container, ROOT / "content") == (16, 112)
        finally:
            await container.close()

    asyncio.run(import_content())
    yield url


def login(client):
    r = client.post("/api/v1/auth/dev", json={"device_id": str(uuid4())})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_learning_flow(database):
    settings = Settings(
        app_env="development", dev_auth=True, database_url=database, session_secret="test" * 12
    )
    with TestClient(create_app(settings)) as client:
        health = client.get("/health")
        assert health.json() == {"status": "ok"}
        assert health.headers["x-trace-id"]
        assert client.get("/ready").status_code == 200
        assert client.get("/api/v1/lessons").status_code == 401
        headers = login(client)
        other = login(client)
        lessons = client.get("/api/v1/lessons", headers=headers).json()
        assert len(lessons) == 16 and lessons[0]["published"]
        lesson = lessons[0]["id"]
        exercises = client.get(f"/api/v1/lessons/{lesson}/exercises", headers=headers).json()
        assert len(exercises) == 15
        exercise_id = exercises[0]["id"]
        assert "accepted_answers" not in exercises[0]
        words = client.get("/api/v1/words?limit=200", headers=headers).json()
        assert len(words) == 112
        path = f"/api/v1/words/{words[0]['id']}/association"
        assert client.get(path, headers=headers).json() is None
        r = client.put(path, headers=headers, json={"text": "Мой образ"})
        assert r.status_code == 200, r.text
        assert client.get(path, headers=headers).json()["text"] == "Мой образ"
        assert client.get(path, headers=other).json() is None
        session = client.post("/api/v1/training/sessions", headers=headers).json()["id"]
        attempt_path = f"/api/v1/exercises/{exercise_id}/attempts"
        body = {"request_id": str(uuid4()), "answer": "am", "session_id": session}
        r = client.post(attempt_path, json=body, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["correct"] is True
        assert client.post(attempt_path, json=body, headers=headers).json()["id"] == r.json()["id"]
        assert (
            client.post(attempt_path, json={**body, "answer": "is"}, headers=headers).status_code
            == 409
        )
        assert client.post(attempt_path, json=body, headers=other).status_code == 404
        assert client.get("/api/v1/progress", headers=headers).json()["attempts"] == 1
        assert client.get("/api/v1/progress", headers=other).json()["attempts"] == 0
    with TestClient(create_app(settings)) as client:
        assert client.get(path, headers=headers).json()["text"] == "Мой образ"
        assert client.get("/api/v1/progress", headers=headers).json()["attempts"] == 1


def test_production_no_dev_login(database):
    with TestClient(
        create_app(
            Settings(
                app_env="production",
                dev_auth=False,
                database_url=database,
                session_secret="test" * 12,
            )
        )
    ) as client:
        assert client.post("/api/v1/auth/dev", json={"device_id": str(uuid4())}).status_code == 404


def test_s3_readiness(database, monkeypatch):
    class Storage:
        unavailable = False

        def __init__(self, _settings):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            pass

        async def check_bucket(self):
            if self.unavailable:
                raise RuntimeError("Недоступен бакет")

    monkeypatch.setattr("backend.app.main.S3", Storage)
    with TestClient(
        create_app(
            Settings(
                database_url=database,
                session_secret="test" * 12,
                s3_enabled=True,
                s3_access_key="test-key",
                s3_secret_key="test-secret",
            )
        )
    ) as client:
        assert client.get("/ready").status_code == 200
        client.app.state.storage.unavailable = True
        assert client.get("/ready").status_code == 503
        assert client.get("/health").status_code == 200
