from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.auth.security import InvalidAuth
from backend.app.auth.service import AuthService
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
        return await AuthService(services.users, request.app.state.settings).authenticate(
            auth.credentials
        )
    except InvalidAuth as exc:
        raise HTTPException(401, str(exc)) from exc


CurrentUser = Annotated[User, Depends(current_user)]
