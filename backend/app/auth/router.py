from typing import Annotated

from fastapi import APIRouter, Depends, Request

from backend.app.auth.schemas import DevLogin, Session, TelegramLogin, UserView
from backend.app.auth.service import AuthService
from backend.app.core.dependencies import CurrentUser, ServicesDep
from backend.app.core.http_schemas import AUTH_RESPONSE, NOT_FOUND_RESPONSE

router = APIRouter(prefix="/auth", tags=["auth"])


def auth_service(request: Request, services: ServicesDep) -> AuthService:
    return AuthService(services.users, request.app.state.settings)


AuthDep = Annotated[AuthService, Depends(auth_service)]


@router.post(
    "/telegram", response_model=Session, summary="Вход через Telegram", responses=AUTH_RESPONSE
)
async def telegram_login(body: TelegramLogin, service: AuthDep):
    return await service.telegram(body.init_data)


@router.post(
    "/dev", response_model=Session, summary="Вход в режиме разработки", responses=NOT_FOUND_RESPONSE
)
async def dev_login(body: DevLogin, service: AuthDep):
    return await service.development(body.device_id)


@router.get("/me", response_model=UserView, summary="Профиль пользователя", responses=AUTH_RESPONSE)
async def me(request: Request, user: CurrentUser):
    return UserView(id=user.id, name=user.name, channel=request.state.auth_channel)
