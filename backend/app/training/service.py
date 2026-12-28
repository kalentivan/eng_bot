from datetime import UTC, datetime
from uuid import uuid4

from backend.app.core.errors import Conflict, NotFound
from backend.app.training.models import AudioListen, TrainingSession
from backend.app.training.repository import AudioListenFilter, TrainingSessionFilter


class TrainingService:
    def __init__(self, repo, listens):
        self.repo = repo
        self.listens = listens

    async def start(self, user_id, mode="written"):
        return await self.repo.create_item(
            TrainingSession(id=uuid4(), user_id=user_id, created_at=datetime.now(UTC), mode=mode)
        )

    async def get(self, user_id, session_id):
        result = await self.repo.get_item(TrainingSessionFilter(id=session_id, user_id=user_id))
        if result is None:
            raise NotFound("Тренировка не найдена")
        return result

    async def record_listen(self, user_id, session_id, exercise, body):
        session = await self.get(user_id, session_id)
        if session.mode != "audio" or exercise.kind != "phrase":
            raise Conflict("Задание не относится к пассивной аудиотренировке")
        result = await self.listens.record(
            AudioListen(
                id=uuid4(),
                user_id=user_id,
                session_id=session_id,
                exercise_id=exercise.id,
                request_id=body.request_id,
                direction=body.direction,
                created_at=datetime.now(UTC),
            )
        )
        if (result.session_id, result.exercise_id, result.direction) != (
            session_id,
            exercise.id,
            body.direction,
        ):
            raise Conflict("Этот идентификатор уже использован для другого прослушивания")
        return result

    async def count_listens(self, user_id):
        return len(
            [item async for item in self.listens.get_items(AudioListenFilter(user_id=user_id))]
        )
