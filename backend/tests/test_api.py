"""Сквозные сценарии на SQLite, а при TEST_DATABASE_URL — на PostgreSQL."""

import asyncio
import os
import time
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
        issued = {"request_id": str(uuid4()), "session_id": session}
        ticket_path = f"/api/v1/exercises/{exercise_id}/ticket"
        ticket = client.post(ticket_path, json=issued, headers=headers).json()
        assert ticket["remaining_ms"] > 0
        assert client.post(ticket_path, json=issued, headers=headers).json()["id"] == ticket["id"]
        assert "correct_answer" not in ticket
        body = {"request_id": ticket["id"], "answer": "am", "session_id": session}
        r = client.post(attempt_path, json=body, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["correct"] is True and r.json()["status"] == "correct"
        assert client.post(attempt_path, json=body, headers=headers).json()["id"] == r.json()["id"]
        assert (
            client.post(attempt_path, json={**body, "answer": "is"}, headers=headers).status_code
            == 409
        )
        assert client.post(attempt_path, json=body, headers=other).status_code == 404
        assert client.get("/api/v1/progress", headers=headers).json()["attempts"] == 1
        assert client.get("/api/v1/progress", headers=other).json()["attempts"] == 0
        personal = client.get("/api/v1/words/personal", headers=headers).json()
        assert [w["id"] for w in personal] == [words[0]["id"]]
        assert client.get("/api/v1/words/personal", headers=other).json() == []
        assert (
            client.put(f"/api/v1/words/{words[1]['id']}/personal", headers=headers).status_code
            == 200
        )
        assert (
            client.put(f"/api/v1/words/{words[1]['id']}/personal", headers=headers).status_code
            == 200
        )
        assert len(client.get(f"/api/v1/lessons/{lesson}/words", headers=headers).json()) == 15
        audio = client.get(f"/api/v1/training/audio?lesson_id={lesson}", headers=headers).json()
        assert len(audio) == 8
        audio_session = client.post(
            "/api/v1/training/sessions", json={"mode": "audio"}, headers=headers
        ).json()["id"]
        listen_body = {
            "exercise_id": audio[0]["exercise_id"],
            "request_id": str(uuid4()),
            "direction": "en_ru",
        }
        listen_path = f"/api/v1/training/sessions/{audio_session}/listens"
        listen = client.post(listen_path, json=listen_body, headers=headers)
        assert listen.status_code == 200, listen.text
        assert (
            client.post(listen_path, json=listen_body, headers=headers).json()["id"]
            == listen.json()["id"]
        )
        assert client.post(listen_path, json=listen_body, headers=other).status_code == 404
        progress = client.get("/api/v1/progress", headers=headers).json()
        assert progress["attempts"] == 1 and progress["audio_listens"] == 1
        assert progress["personal_words"] == 2 and progress["accuracy"] == 100
        assert progress["lessons"][0]["percentage"] == 6.7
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


def test_written_deadline(database):
    settings = Settings(
        app_env="development",
        dev_auth=True,
        database_url=database,
        session_secret="test" * 12,
        written_limit_seconds=1,
    )
    with TestClient(create_app(settings)) as client:
        headers = login(client)
        lessons = client.get("/api/v1/lessons", headers=headers).json()
        exercise_id = client.get(
            f"/api/v1/lessons/{lessons[0]['id']}/exercises", headers=headers
        ).json()[0]["id"]
        base = f"/api/v1/exercises/{exercise_id}"
        assert (
            client.post(
                base + "/attempts",
                json={"request_id": str(uuid4()), "answer": "am"},
                headers=headers,
            ).status_code
            == 404
        )
        ticket = client.post(
            base + "/ticket", json={"request_id": str(uuid4())}, headers=headers
        ).json()
        time.sleep(1.05)
        body = {"request_id": ticket["id"], "answer": "am"}
        response = client.post(base + "/attempts", json=body, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "timeout" and not response.json()["correct"]
        assert response.json()["correct_answer"] == "am"
        assert (
            client.post(base + "/attempts", json=body, headers=headers).json()["id"]
            == response.json()["id"]
        )
        p = client.get("/api/v1/progress", headers=headers).json()
        assert (
            p["timeout_attempts"] == 1 and p["accuracy"] == 0 and p["lessons"][0]["percentage"] == 0
        )


def test_mnemonic_flow(database):
    settings = Settings(
        app_env="development",
        dev_auth=True,
        database_url=database,
        session_secret="test" * 12,
        ai_provider="demo",
        ai_minute_limit=8,
        stt_enabled=True,
    )
    with TestClient(create_app(settings)) as client:
        headers, other = login(client), login(client)
        word = client.get("/api/v1/words", headers=headers).json()[0]
        base = f"/api/v1/words/{word['id']}/association"
        body = {"request_id": str(uuid4())}
        first = client.post(base + "/suggestions", headers=headers, json=body)
        assert first.status_code == 200, first.text
        assert (
            client.post(base + "/suggestions", headers=headers, json=body).json()["id"]
            == first.json()["id"]
        )
        second = client.post(
            base + "/suggestions", headers=headers, json={"request_id": str(uuid4())}
        )
        assert second.json()["text"] != first.json()["text"]
        generated = client.post(
            base + "/image", headers=headers, json={"request_id": str(uuid4()), "description": ""}
        )
        assert generated.status_code == 200, generated.text
        image_id = generated.json()["id"]
        saved = client.get(base, headers=headers).json()
        assert saved["text"] == generated.json()["text"] and saved["image_id"] == image_id
        img = client.get(f"/api/v1/images/{image_id}", headers=headers)
        assert img.status_code == 200 and img.headers["content-type"].startswith("image/svg+xml")
        assert client.get(f"/api/v1/images/{image_id}", headers=other).status_code == 404
        assert len(client.get("/api/v1/words/personal", headers=headers).json()) == 1
        assert client.get("/api/v1/words/personal", headers=other).json() == []
        replacement = client.post(
            base + "/image",
            headers=headers,
            json={"request_id": str(uuid4()), "description": "Красный дом"},
        )
        assert replacement.status_code == 200, replacement.text
        assert client.get(base, headers=headers).json()["image_description"] == "Красный дом"
        cached = client.post(
            base + "/image",
            headers=headers,
            json={"request_id": str(uuid4()), "description": "Красный дом"},
        )
        assert cached.status_code == 200, cached.text
        assert (
            client.get(f"/api/v1/images/{cached.json()['id']}", headers=headers).content
            == client.get(f"/api/v1/images/{replacement.json()['id']}", headers=headers).content
        )

        regenerated = client.post(
            base + "/image",
            headers=headers,
            json={"request_id": str(uuid4()), "description": "Красный дом", "regenerate": True},
        )
        assert regenerated.status_code == 200, regenerated.text
        assert (
            client.get(f"/api/v1/images/{regenerated.json()['id']}", headers=headers).content
            != client.get(f"/api/v1/images/{cached.json()['id']}", headers=headers).content
        )
        cached = regenerated
        from unittest.mock import AsyncMock

        client.app.state.services.mnemonics.provider.image = AsyncMock(
            side_effect=RuntimeError("test")
        )
        failed = client.post(
            base + "/image",
            headers=headers,
            json={"request_id": str(uuid4()), "description": "Ошибка"},
        )
        assert failed.status_code == 503, failed.text
        assert client.get(base, headers=headers).json()["image_id"] == cached.json()["id"]
        client.put(base, headers=headers, json={"text": "Другая ассоциация"})
        saved = client.get(base, headers=headers).json()
        assert saved["image_description"] == "Красный дом" and saved["text"] == "Другая ассоциация"

        client.app.state.stt = AsyncMock()
        client.app.state.stt.transcribe.return_value = "Продиктованный текст"
        transcript = client.post(
            f"/api/v1/speech/transcribe?request_id={uuid4()}",
            headers={**headers, "Content-Type": "audio/webm"},
            content=b"audio",
        )
        assert transcript.status_code == 200, transcript.text
        assert transcript.json()["text"] == "Продиктованный текст"
        assert client.get(base, headers=headers).json()["text"] == "Другая ассоциация"

        # Квота учитывает и неудачные вызовы; другой пользователь имеет независимый лимит.
        limited = client.post(
            base + "/suggestions", headers=headers, json={"request_id": str(uuid4())}
        )
        assert limited.status_code == 429, limited.text
        assert (
            client.post(
                base + "/suggestions", headers=other, json={"request_id": str(uuid4())}
            ).status_code
            == 200
        )


def test_subscription_and_signed_payment(database):
    """Серверный дедлайн, точные суммы, подпись, идемпотентность и продление."""
    import hashlib
    from datetime import UTC, datetime, timedelta
    from uuid import UUID

    from sqlalchemy import update

    from backend.app.auth.security import issue_token
    from backend.app.billing.service import add_months
    from backend.app.users.models import UserTable

    secret = "test" * 12
    settings = Settings(
        app_env="development",
        dev_auth=True,
        database_url=database,
        session_secret=secret,
        billing_enabled=True,
        billing_test_mode=True,
        robokassa_merchant_login="test-shop",
        robokassa_password1="test-password-1",
        robokassa_password2="test-password-2",
    )
    with TestClient(create_app(settings)) as client:
        headers, other = login(client), login(client)
        user_id = UUID(client.get("/api/v1/auth/me", headers=headers).json()["id"])
        status = "/api/v1/billing/status"
        trial = client.get(status, headers=headers).json()
        assert trial["allowed"] and trial["state"] == "trial"
        assert client.get(status, headers=headers).json()["trial_ends_at"] == trial["trial_ends_at"]
        assert client.get("/api/v1/lessons", headers=headers).status_code == 200
        plans = client.get("/api/v1/billing/plans", headers=headers).json()
        assert [(p["months"], p["amount_kopecks"]) for p in plans] == [
            (1, 39000),
            (2, 68000),
            (12, 390000),
        ]

        mini = {"Authorization": f"Bearer {issue_token(user_id, secret, 3600, 'telegram')}"}
        assert client.get("/api/v1/billing/plans", headers=mini).status_code == 403
        assert not client.get(status, headers=mini).json()["can_purchase"]
        order_path = "/api/v1/billing/orders"
        assert (
            client.post(
                order_path, headers=mini, json={"request_id": str(uuid4()), "plan_code": "month"}
            ).status_code
            == 403
        )

        # Сдвиг существующего пробного периода без изменения реальных часов.
        async def expire():
            container = create_container(database)
            try:
                async with container.transaction() as session:
                    await session.exec(
                        update(UserTable)
                        .where(UserTable.id == user_id)
                        .values(trial_started_at=datetime.now(UTC) - timedelta(days=8))
                    )
            finally:
                await container.close()

        asyncio.run(expire())
        assert client.get(status, headers=headers).json()["state"] == "expired"
        assert client.get("/api/v1/lessons", headers=headers).status_code == 402
        assert client.get("/api/v1/progress", headers=headers).status_code == 200

        from urllib.parse import parse_qs, urlparse

        body = {"request_id": str(uuid4()), "plan_code": "month"}
        order = client.post(order_path, headers=headers, json=body)
        assert order.status_code == 200, order.text
        order = order.json()
        assert client.post(order_path, headers=headers, json=body).json()["id"] == order["id"]
        assert (
            client.post(order_path, headers=headers, json={**body, "plan_code": "year"}).status_code
            == 409
        )
        assert client.get(order_path + "/" + order["id"], headers=other).status_code == 404
        fields = parse_qs(urlparse(order["checkout_url"]).query)
        invoice = fields["InvId"][0]
        assert fields["OutSum"] == ["390.00"] and fields["IsTest"] == ["1"]
        assert fields["SignatureValue"] == [
            hashlib.sha256(f"test-shop:390.00:{invoice}:test-password-1".encode()).hexdigest()
        ]

        result = "/api/v1/billing/robokassa/result"

        def notice(amount, password="test-password-2"):
            return {
                "OutSum": amount,
                "InvId": invoice,
                "SignatureValue": hashlib.sha256(
                    f"{amount}:{invoice}:{password}".encode()
                ).hexdigest(),
            }

        assert client.post(result, data=notice("390.00", "wrong")).status_code == 400
        assert client.post(result, data=notice("1.00")).status_code == 409
        assert client.get(status, headers=headers).json()["state"] == "expired"
        paid = client.post(result, data=notice("390.00"))
        assert paid.status_code == 200 and paid.text == f"OK{invoice}"
        first = client.get(status, headers=headers).json()
        assert first["state"] == "paid" and first["allowed"]
        assert client.post(result, data=notice("390.00")).status_code == 200
        assert client.get(status, headers=headers).json()["access_until"] == first["access_until"]
        assert client.get("/api/v1/lessons", headers=headers).status_code == 200

        second = client.post(
            order_path,
            headers=headers,
            json={"request_id": str(uuid4()), "plan_code": "two_months"},
        ).json()
        invoice = parse_qs(urlparse(second["checkout_url"]).query)["InvId"][0]
        assert client.post(result, data=notice("680.00")).status_code == 200
        until = client.get(status, headers=headers).json()["access_until"]
        assert datetime.fromisoformat(until) == add_months(
            datetime.fromisoformat(first["access_until"]), 2
        )


def test_oidc_signature_and_nonce():
    import time

    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    from backend.app.auth.security import InvalidAuth
    from backend.app.auth.web_login import ISSUER, validate_identity

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    data = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    data["kid"] = "test"
    claims = {
        "sub": "not-telegram-id",
        "id": 423456,
        "name": "Ученик",
        "iss": ISSUER,
        "aud": "12345",
        "exp": int(time.time()) + 60,
        "iat": int(time.time()),
        "nonce": "login-nonce",
    }
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})
    assert validate_identity(token, {"keys": [data]}, "12345", "login-nonce").id == 423456
    with pytest.raises(InvalidAuth):
        validate_identity(token, {"keys": [data]}, "12345", "wrong-nonce")
    with pytest.raises(InvalidAuth):
        validate_identity(token, {"keys": [data]}, "wrong-audience", "login-nonce")


def test_web_subscription_preserves_trial_and_refund(database, monkeypatch):
    from datetime import UTC, datetime, timedelta
    from urllib.parse import parse_qs, urlparse
    from uuid import UUID

    from backend.app.auth import web_login
    from backend.app.auth.security import TelegramIdentity, issue_token
    from backend.app.billing.repository import PaymentRepository
    from backend.app.billing.robokassa import Robokassa
    from backend.app.billing.service import BillingService, add_months

    settings = Settings(
        app_env="production",
        database_url=database,
        session_secret="test" * 12,
        billing_enabled=True,
        billing_web_origin="https://pay.example.test",
        webapp_url="https://mini.example.test",
        telegram_login_client_id="123456",
        telegram_login_client_secret="test-oidc-secret",
        robokassa_merchant_login="test-shop",
        robokassa_password1="test-password-1",
        robokassa_password2="test-password-2",
        dev_auth=False,
    )
    telegram_id = 100_000_000 + uuid4().int % 1_000_000_000

    async def exchange(settings, code, claims):
        assert code == "test-code"
        assert claims["nonce"] and claims["verifier"]
        return TelegramIdentity(id=telegram_id, first_name="Тест")

    monkeypatch.setattr(web_login, "exchange", exchange)
    with TestClient(create_app(settings), base_url=settings.billing_web_origin) as client:
        start = client.get("/api/v1/auth/web/start", follow_redirects=False)
        assert start.status_code == 303
        assert urlparse(start.headers["location"]).netloc == "oauth.telegram.org"
        query = parse_qs(urlparse(start.headers["location"]).query)
        assert query["code_challenge_method"] == ["S256"]
        assert "HttpOnly" in start.headers["set-cookie"]
        callback = "/api/v1/auth/web/callback"
        assert (
            client.get(callback, params={"state": "forged", "code": "test-code"}).status_code == 401
        )
        result = client.get(
            callback,
            params={"state": query["state"][0], "code": "test-code"},
            follow_redirects=False,
        )
        assert result.status_code == 303
        assert result.headers["location"] == settings.billing_web_origin + "/"
        session = client.post(
            "/api/v1/auth/web/session", headers={"Origin": settings.billing_web_origin}
        )
        assert session.status_code == 200, session.text
        assert session.json()["user"]["channel"] == "web"
        headers = {"Authorization": f"Bearer {session.json()['access_token']}"}
        uid = UUID(session.json()["user"]["id"])
        status = "/api/v1/billing/status"
        trial = client.get(status, headers=headers).json()
        assert trial["state"] == "trial" and trial["can_purchase"]
        assert (
            client.get(
                "/api/v1/billing/plans", headers={**headers, "Host": "mini.example.test"}
            ).status_code
            == 403
        )
        mini = {"Authorization": f"Bearer {issue_token(uid, 'test' * 12, 3600, 'telegram')}"}
        assert not client.get(status, headers=mini).json()["can_purchase"]
        order = client.post(
            "/api/v1/billing/orders",
            headers=headers,
            json={"request_id": str(uuid4()), "plan_code": "year"},
        ).json()
        invoice = parse_qs(urlparse(order["checkout_url"]).query)["InvId"][0]
        notice = {
            "OutSum": "3900.00",
            "InvId": invoice,
            "SignatureValue": Robokassa.digest("3900.00", invoice, "test-password-2"),
        }
        url = "/api/v1/billing/robokassa/result"
        assert client.post(url, data=notice).status_code == 200
        access = client.get(status, headers=mini).json()
        assert datetime.fromisoformat(access["access_until"]) == add_months(
            datetime.fromisoformat(trial["access_until"]), 12
        )

        async def refund():
            container = create_container(database)
            try:
                repo = container.get_repository(PaymentRepository)
                # Боевой платёж не учитывается тестовым сервисом.
                test = await BillingService(repo, True, True).status(uid)
                assert test.state == "trial"
                await repo.refund(int(invoice), datetime.now(UTC))
                await repo.refund(int(invoice), datetime.now(UTC) + timedelta(seconds=1))
            finally:
                await container.close()

        asyncio.run(refund())
        assert client.post(url, data=notice).status_code == 200
        assert client.get(status, headers=mini).json()["access_until"] == trial["access_until"]
        assert client.get(status, headers=mini).json()["state"] == "trial"
