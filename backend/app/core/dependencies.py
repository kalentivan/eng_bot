from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.security import InvalidAuth, verify_token
from app.core.services import Services
from app.users.models import User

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
        user_id = verify_token(
            auth.credentials, request.app.state.settings.session_secret.get_secret_value()
        )
    except InvalidAuth as exc:
        raise HTTPException(401, str(exc)) from exc
    user = await services.users.get(user_id)
    if user is None:
        raise HTTPException(401, "Пользователь не найден")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
