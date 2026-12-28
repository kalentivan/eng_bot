from uuid import UUID, uuid4

from backend.app.core.persistence import IdFilter
from backend.app.users.models import User
from backend.app.users.repository import UserRepository


class UserService:
    def __init__(self, repository: UserRepository):
        self.repository = repository

    async def telegram(self, telegram_id: int, name: str) -> User:
        return await self.repository.resolve(
            User(id=uuid4(), telegram_id=telegram_id, name=name[:128]), "telegram_id"
        )

    async def development(self, key: UUID) -> User:
        return await self.repository.resolve(
            User(id=uuid4(), dev_key=str(key), name="Ученик"), "dev_key"
        )

    async def get(self, user_id: UUID) -> User | None:
        return await self.repository.get_item(IdFilter(id=user_id))
