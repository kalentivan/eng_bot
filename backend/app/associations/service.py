from datetime import UTC, datetime
from uuid import uuid4

from backend.app.associations.models import Association
from backend.app.associations.repository import AssociationFilter
from backend.app.core.logging import logged_operation, logger


class AssociationService:
    def __init__(self, repo, vocabulary):
        self.repo = repo
        self.vocabulary = vocabulary

    async def get(self, user_id, word_id):
        await self.vocabulary.get(word_id)
        return await self.repo.get_item(AssociationFilter(user_id=user_id, word_id=word_id))

    @logged_operation()
    async def save(self, user_id, word_id, text):
        await self.vocabulary.get(word_id)
        result = await self.repo.save(
            Association(
                id=uuid4(),
                user_id=user_id,
                word_id=word_id,
                text=text,
                updated_at=datetime.now(UTC),
            )
        )
        logger.bind(user_id=user_id, word_id=word_id).info("Ассоциация сохранена")
        return result
