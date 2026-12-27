from fastapi import APIRouter, HTTPException, Request

from app.auth.schemas import DevLogin, Session, TelegramLogin, UserView
from app.auth.security import InvalidAuth, issue_token, validate_init_data
from app.core.dependencies import CurrentUser, ServicesDep

router = APIRouter(prefix="/auth", tags=["auth"])


def session_for(user, settings):
    return Session(
        access_token=issue_token(
            user.id, settings.session_secret.get_secret_value(), settings.session_ttl
        ),
        user=UserView(id=user.id, name=user.name),
        expires_in=settings.session_ttl,
    )


@router.post("/telegram", response_model=Session)
async def telegram_login(body: TelegramLogin, request: Request, services: ServicesDep):
    settings = request.app.state.settings
    try:
        identity = validate_init_data(
            body.init_data,
            settings.telegram_bot_token.get_secret_value(),
            settings.telegram_auth_max_age,
        )
    except InvalidAuth as exc:
        raise HTTPException(401, str(exc)) from exc
    user = await services.users.telegram(
        identity.id, f"{identity.first_name} {identity.last_name}".strip()
    )
    return session_for(user, settings)


@router.post("/dev", response_model=Session)
async def dev_login(body: DevLogin, request: Request, services: ServicesDep):
    settings = request.app.state.settings
    if not settings.dev_auth:
        raise HTTPException(404, "Не найдено")
    return session_for(await services.users.development(body.device_id), settings)


@router.get("/me", response_model=UserView)
async def me(user: CurrentUser):
    return UserView(id=user.id, name=user.name)
