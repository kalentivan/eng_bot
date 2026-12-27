import hashlib
import hmac
import json
import time
from typing import Literal
from urllib.parse import parse_qsl
from uuid import UUID

import jwt
from pydantic import BaseModel, Field, ValidationError


class InvalidAuth(ValueError):
    pass


class TelegramIdentity(BaseModel):
    id: int = Field(strict=True, gt=0, le=2**63 - 1)
    first_name: str = Field(min_length=1, max_length=128)
    last_name: str = Field(default="", max_length=128)


def validate_init_data(
    raw: str, token: str, max_age: int, now: int | None = None
) -> TelegramIdentity:
    if not token or len(raw) > 16384:
        raise InvalidAuth("Авторизация Telegram недоступна")
    try:
        pairs = parse_qsl(raw, strict_parsing=True, keep_blank_values=True, max_num_fields=40)
        values = dict(pairs)
        if len(pairs) != len(values):
            raise ValueError("Duplicate fields")
        expected = values.pop("hash")
        check = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        actual = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(actual, expected):
            raise ValueError("Invalid hash")
        timestamp = int(values["auth_date"])
        current = int(time.time()) if now is None else now
        if timestamp > current + 30 or current - timestamp > max_age:
            raise ValueError("Expired auth data")
        return TelegramIdentity.model_validate(json.loads(values["user"]))
    except (ValueError, KeyError, TypeError, ValidationError) as exc:
        raise InvalidAuth("Неверная или устаревшая авторизация Telegram") from exc


AuthChannel = Literal["telegram", "web", "dev"]


def issue_token(user_id: UUID, secret: str, ttl: int, channel: AuthChannel = "telegram") -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": str(user_id),
            "channel": channel,
            "iat": now,
            "exp": now + ttl,
            "iss": "eng-trainer",
            "aud": "eng-api",
        },
        secret,
        algorithm="HS256",
    )


def verify_session(token: str, secret: str) -> tuple[UUID, AuthChannel]:
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            issuer="eng-trainer",
            audience="eng-api",
            options={"require": ["sub", "iat", "exp", "iss", "aud"]},
        )
        channel = claims.get("channel", "telegram")
        if channel not in {"telegram", "web", "dev"}:
            raise ValueError("Unknown channel")
        return UUID(claims["sub"]), channel
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise InvalidAuth("Сессия истекла или недействительна") from exc


def verify_token(token: str, secret: str) -> UUID:
    return verify_session(token, secret)[0]
