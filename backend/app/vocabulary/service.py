from datetime import UTC, datetime
from uuid import uuid4

from backend.app.core.errors import NotFound
from backend.app.core.persistence import IdFilter
from backend.app.vocabulary.models import PersonalWord
from backend.app.vocabulary.repository import LessonWordFilter, PersonalWordFilter


class VocabularyService:
    def __init__(self, repo, lesson_words, personal_words):
        self.repo = repo
        self.lesson_words = lesson_words
        self.personal_words = personal_words

    async def list(self, offset: int, limit: int):
        # Словарь MVP ограничен; при расширении перенести пагинацию в БД.
        items = [item async for item in self.repo.get_items()]
        return sorted(items, key=lambda x: x.english)[offset : offset + limit]

    async def get(self, word_id):
        item = await self.repo.get_item(IdFilter(id=word_id))
        if item is None:
            raise NotFound("Слово не найдено")
        return item

    async def for_lesson(self, lesson_id):
        links = [
            link
            async for link in self.lesson_words.get_items(LessonWordFilter(lesson_id=lesson_id))
        ]
        return sorted(
            [await self.get(link.word_id) for link in links],
            key=lambda word: word.english.casefold(),
        )

    async def personal(self, user_id, offset=0, limit=200, search=""):
        links = [
            link
            async for link in self.personal_words.get_items(PersonalWordFilter(user_id=user_id))
        ]
        words = sorted(
            [await self.get(link.word_id) for link in links],
            key=lambda word: word.english.casefold(),
        )
        if search:
            words = [
                word
                for word in words
                if search.casefold() in f"{word.english} {word.russian}".casefold()
            ]
        return words[offset : offset + limit]

    async def count_personal(self, user_id):
        return len(
            [
                link
                async for link in self.personal_words.get_items(PersonalWordFilter(user_id=user_id))
            ]
        )

    async def add(self, user_id, word_id):
        await self.get(word_id)
        return await self.personal_words.add(
            PersonalWord(id=uuid4(), user_id=user_id, word_id=word_id, created_at=datetime.now(UTC))
        )
