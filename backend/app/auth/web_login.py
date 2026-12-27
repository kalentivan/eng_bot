"""Telegram OIDC для отдельного веб-сайта. Ключи и обмен кода — только на сервере."""

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode, urlparse

import aiohttp
import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from backend.app.auth.schemas import Session, UserView
from backend.app.auth.security import InvalidAuth, TelegramIdentity, verify_session
from backend.app.auth.service import AuthService
from backend.app.core.dependencies import ServicesDep
from backend.app.core.errors import NotFound, ProviderUnavailable

router = APIRouter(prefix="/auth/web", tags=["auth"])
ISSUER = "https://oauth.telegram.org"
STATE_COOKIE = "eng_oidc_state"
SESSION_COOKIE = "eng_web_session"
STATE_PATH = "/api/v1/auth/web/callback"
SESSION_PATH = "/api/v1/auth/web/session"


def check_site(request: Request):
    settings = request.app.state.settings
    origin = settings.billing_web_origin
    if (
        not origin
        or not settings.telegram_login_client_id
        or not settings.telegram_login_client_secret.get_secret_value()
    ):
        raise NotFound("Авторизация на сайте не настроена")
    if request.headers.get("host") != urlparse(origin).netloc:
        raise HTTPException(403, "Вход доступен только на отдельном сайте")
    return settings


def redirect_uri(settings):
    return settings.billing_web_origin + STATE_PATH


def create_authorization(settings):
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    now = datetime.now(UTC)
    cookie = jwt.encode(
        {
            "state": state,
            "nonce": nonce,
            "verifier": verifier,
            "iat": now,
            "exp": now + timedelta(minutes=10),
            "aud": "eng-oidc",
            "iss": "eng-trainer",
        },
        settings.session_secret.get_secret_value(),
        algorithm="HS256",
    )
    url = (
        ISSUER
        + "/auth?"
        + urlencode(
            {
                "client_id": settings.telegram_login_client_id,
                "redirect_uri": redirect_uri(settings),
                "response_type": "code",
                "scope": "openid profile",
                "state": state,
                "nonce": nonce,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
    )
    return url, cookie


def validate_state(settings, signed, state):
    try:
        claims = jwt.decode(
            signed,
            settings.session_secret.get_secret_value(),
            algorithms=["HS256"],
            audience="eng-oidc",
            issuer="eng-trainer",
            options={"require": ["exp", "iat", "state", "nonce", "verifier"]},
        )
        if not secrets.compare_digest(claims["state"], state):
            raise ValueError("state")
        return claims
    except (jwt.PyJWTError, TypeError, ValueError, KeyError) as exc:
        raise InvalidAuth("Запрос входа устарел или недействителен") from exc


def validate_identity(id_token: str, jwks: dict, client_id: str, nonce: str) -> TelegramIdentity:
    try:
        header = jwt.get_unverified_header(id_token)
        if header.get("alg") != "RS256":
            raise ValueError("algorithm")
        key = next(
            x for x in jwks["keys"] if x.get("kid") == header.get("kid") and x.get("kty") == "RSA"
        )
        claims = jwt.decode(
            id_token,
            jwt.PyJWK.from_dict(key, algorithm="RS256").key,
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=client_id,
            options={"require": ["sub", "exp", "iat", "id", "nonce"]},
        )
        if not secrets.compare_digest(claims["nonce"], nonce):
            raise ValueError("nonce")
        # Telegram ID берём из подписанного id, а не из отличающегося OIDC sub.
        return TelegramIdentity(id=claims["id"], first_name=(claims.get("name") or "Ученик")[:128])
    except (jwt.PyJWTError, StopIteration, KeyError, ValueError, TypeError) as exc:
        raise InvalidAuth("Telegram не подтвердил личность") from exc


async def exchange(settings, code, claims):
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as client:
            async with client.post(
                ISSUER + "/token",
                auth=aiohttp.BasicAuth(
                    settings.telegram_login_client_id,
                    settings.telegram_login_client_secret.get_secret_value(),
                ),
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": redirect_uri(settings),
                    "client_id": settings.telegram_login_client_id,
                    "code_verifier": claims["verifier"],
                },
                allow_redirects=False,
            ) as response:
                response.raise_for_status()
                result = await response.json()
            async with client.get(
                ISSUER + "/.well-known/jwks.json", allow_redirects=False
            ) as response:
                response.raise_for_status()
                jwks = await response.json()
        return validate_identity(
            result["id_token"], jwks, settings.telegram_login_client_id, claims["nonce"]
        )
    except (aiohttp.ClientError, TimeoutError, ValueError, KeyError) as exc:
        if isinstance(exc, InvalidAuth):
            raise
        raise ProviderUnavailable("Вход Telegram временно недоступен") from exc


@router.get("/start", summary="Начало входа на отдельном веб-сайте")
async def start(request: Request):
    settings = check_site(request)
    url, cookie = create_authorization(settings)
    response = RedirectResponse(url, status_code=303, headers={"Cache-Control": "no-store"})
    response.set_cookie(
        STATE_COOKIE,
        cookie,
        max_age=600,
        httponly=True,
        secure=True,
        samesite="lax",
        path=STATE_PATH,
    )
    return response


@router.get("/callback", summary="Серверный callback Telegram OIDC")
async def callback(request: Request, services: ServicesDep, code: str = "", state: str = ""):
    settings = check_site(request)
    claims = validate_state(settings, request.cookies.get(STATE_COOKIE, ""), state)
    if not code or len(code) > 2048:
        raise InvalidAuth("Вход не подтверждён")
    identity = await exchange(settings, code, claims)
    session = await AuthService(services.users, settings).web(identity.id, identity.first_name)
    response = RedirectResponse(
        settings.billing_web_origin + "/", status_code=303, headers={"Cache-Control": "no-store"}
    )
    response.delete_cookie(
        STATE_COOKIE, path=STATE_PATH, secure=True, httponly=True, samesite="lax"
    )
    response.set_cookie(
        SESSION_COOKIE,
        session.access_token,
        max_age=60,
        httponly=True,
        secure=True,
        samesite="strict",
        path=SESSION_PATH,
    )
    return response


@router.post("/session", response_model=Session, summary="Получить веб-сессию после входа")
async def web_session(request: Request, response: Response, services: ServicesDep):
    settings = check_site(request)
    if request.headers.get("origin") != settings.billing_web_origin:
        raise HTTPException(403, "Не тот адрес веб-приложения")
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise NotFound("Новая сессия отсутствует")
    _, channel = verify_session(token, settings.session_secret.get_secret_value())
    if channel != "web":
        raise InvalidAuth("Недействительная веб-сессия")
    user = await AuthService(services.users, settings).authenticate(token)
    response.delete_cookie(
        SESSION_COOKIE, path=SESSION_PATH, secure=True, httponly=True, samesite="strict"
    )
    response.headers["Cache-Control"] = "no-store"
    return Session(
        access_token=token,
        expires_in=settings.session_ttl,
        user=UserView(id=user.id, name=user.name, channel="web"),
    )
