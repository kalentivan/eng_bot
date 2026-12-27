from datetime import UTC, datetime
from uuid import uuid4

from backend.app.core.errors import NotFound
from backend.app.training.models import TrainingSession
from backend.app.training.repository import TrainingSessionFilter


class TrainingService:
    def __init__(self, repo):
        self.repo = repo

    async def start(self, user_id):
        return await self.repo.create_item(
            TrainingSession(id=uuid4(), user_id=user_id, created_at=datetime.now(UTC))
        )

    async def get(self, user_id, session_id):
        result = await self.repo.get_item(TrainingSessionFilter(id=session_id, user_id=user_id))
        if result is None:
            raise NotFound("Тренировка не найдена")
        return result
