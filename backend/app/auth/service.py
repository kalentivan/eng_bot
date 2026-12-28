"""Сценарии авторизации, не зависящие от HTTP-слоя."""

from uuid import UUID

from backend.app.auth.schemas import Session, UserView
from backend.app.auth.security import (
    AuthChannel,
    InvalidAuth,
    issue_token,
    validate_init_data,
    verify_token,
)
from backend.app.core.config import Settings
from backend.app.core.errors import NotFound
from backend.app.core.logging import logger
from backend.app.users.models import User
from backend.app.users.service import UserService


class AuthService:
    def __init__(self, users: UserService, settings: Settings):
        self.users = users
        self.settings = settings

    def _session(self, user: User, channel: AuthChannel = "telegram") -> Session:
        logger.bind(user_id=user.id).info("Сессия пользователя выдана")
        return Session(
            access_token=issue_token(
                user.id,
                self.settings.session_secret.get_secret_value(),
                self.settings.session_ttl,
                channel,
            ),
            user=UserView(id=user.id, name=user.name, channel=channel),
            expires_in=self.settings.session_ttl,
        )

    async def telegram(self, init_data: str) -> Session:
        identity = validate_init_data(
            init_data,
            self.settings.telegram_bot_token.get_secret_value(),
            self.settings.telegram_auth_max_age,
        )
        user = await self.users.telegram(
            identity.id, f"{identity.first_name} {identity.last_name}".strip()
        )
        return self._session(user)

    async def development(self, device_id: UUID) -> Session:
        if not self.settings.dev_auth:
            raise NotFound("Не найдено")
        return self._session(await self.users.development(device_id), "dev")

    async def web(self, telegram_id: int, name: str) -> Session:
        return self._session(await self.users.telegram(telegram_id, name), "web")

    async def authenticate(self, token: str) -> User:
        user_id = verify_token(token, self.settings.session_secret.get_secret_value())
        user = await self.users.get(user_id)
        if user is None:
            raise InvalidAuth("Пользователь не найден")
        return user
