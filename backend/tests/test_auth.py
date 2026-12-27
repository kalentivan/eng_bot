import hashlib
import hmac
import json
from urllib.parse import urlencode
from uuid import uuid4

import pytest

from backend.app.auth.security import InvalidAuth, issue_token, validate_init_data, verify_token
from backend.app.core.config import Settings


def signed_init_data(now, user_id=42, token="test-token"):
    values = {"auth_date": str(now), "user": json.dumps({"id": user_id, "first_name": "Иван"})}
    check = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    values["hash"] = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(values)


def test_telegram_signature():
    data = signed_init_data(1000)
    assert validate_init_data(data, "test-token", 300, now=1010).id == 42


@pytest.mark.parametrize(
    "data,token,now",
    [
        (signed_init_data(1000), "wrong", 1010),
        (signed_init_data(1000), "test-token", 1400),
        (signed_init_data(1000), "test-token", 800),
        (signed_init_data(1000) + "&auth_date=1000", "test-token", 1010),
        (signed_init_data(1000).replace("42", "43"), "test-token", 1010),
    ],
)
def test_bad_telegram_auth(data, token, now):
    with pytest.raises(InvalidAuth):
        validate_init_data(data, token, 300, now=now)


def test_jwt():
    uid = uuid4()
    token = issue_token(uid, "a" * 32, 60)
    assert verify_token(token, "a" * 32) == uid
    with pytest.raises(InvalidAuth):
        verify_token(token, "b" * 32)


def test_development_auth_not_allowed_in_production():
    with pytest.raises(ValueError):
        Settings(dev_auth=True, app_env="production", session_secret="a" * 32)
