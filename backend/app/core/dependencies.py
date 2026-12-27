from typing import Annotated
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.auth.security import InvalidAuth, verify_session
from backend.app.auth.service import AuthService
from backend.app.core.errors import SubscriptionRequired
from backend.app.core.services import Services
from backend.app.users.models import User

bearer = HTTPBearer(auto_error=False)


def get_services(request: Request) -> Services:
    return request.app.state.services


ServicesDep = Annotated[Services, Depends(get_services)]


async def current_user(
    request: Request,
    services: ServicesDep,
    auth: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    if auth is None:
        raise HTTPException(401, "Необходимо войти")
    try:
        settings = request.app.state.settings
        _, channel = verify_session(auth.credentials, settings.session_secret.get_secret_value())
        if channel == "dev" and not settings.dev_auth:
            raise InvalidAuth("Демо-режим отключён")
        request.state.auth_channel = channel
        return await AuthService(services.users, settings).authenticate(auth.credentials)
    except InvalidAuth as exc:
        raise HTTPException(401, str(exc)) from exc


CurrentUser = Annotated[User, Depends(current_user)]


async def require_access(user: CurrentUser, services: ServicesDep):
    status = await services.billing.status(user.id)
    if not status.allowed:
        raise SubscriptionRequired("Срок доступа истёк")
    return user


async def web_user(request: Request, user: CurrentUser):
    settings = request.app.state.settings
    channel = request.state.auth_channel
    if channel != "web" and not (
        channel == "dev" and settings.dev_auth and settings.billing_test_mode
    ):
        raise HTTPException(403, "Платежи доступны только в отдельном веб-приложении")
    # Защита от случайного использования рублёвого checkout на origin Mini App.
    if channel == "web":
        expected = settings.billing_web_origin
        origin = request.headers.get("origin")
        if (
            not expected
            or request.headers.get("host") != urlparse(expected).netloc
            or (origin and origin != expected)
        ):
            raise HTTPException(403, "Не тот адрес веб-приложения")
    return user


WebUser = Annotated[User, Depends(web_user)]
