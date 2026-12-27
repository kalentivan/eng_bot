from backend.app.core.errors import NotFound
from backend.app.core.persistence import IdFilter


class VocabularyService:
    def __init__(self, repo):
        self.repo = repo

    async def list(self, offset: int, limit: int):
        # Словарь MVP ограничен; при расширении перенести пагинацию в БД.
        items = [item async for item in self.repo.get_items()]
        return sorted(items, key=lambda x: x.english)[offset : offset + limit]

    async def get(self, word_id):
        item = await self.repo.get_item(IdFilter(id=word_id))
        if item is None:
            raise NotFound("Слово не найдено")
        return item
