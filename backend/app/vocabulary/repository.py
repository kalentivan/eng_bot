from uuid import UUID

from metaorm import BaseRepository

from backend.app.core.persistence import IdFilter, insert_for
from backend.app.vocabulary.models import (
    LessonWord,
    LessonWordTable,
    PersonalWord,
    PersonalWordTable,
    Word,
    WordTable,
)


class WordRepository(BaseRepository[Word], table=WordTable, filter_=IdFilter, dto=Word):
    pass


class LessonWordFilter(IdFilter):
    lesson_id: UUID | None = None


class PersonalWordFilter(IdFilter):
    user_id: UUID | None = None
    word_id: UUID | None = None


class LessonWordRepository(
    BaseRepository[LessonWord], table=LessonWordTable, filter_=LessonWordFilter, dto=LessonWord
):
    pass


class PersonalWordRepository(
    BaseRepository[PersonalWord],
    table=PersonalWordTable,
    filter_=PersonalWordFilter,
    dto=PersonalWord,
):
    async def add(self, item: PersonalWord):
        async with self.transaction() as session:
            await session.exec(
                insert_for(session, PersonalWordTable)
                .values(item.model_dump())
                .on_conflict_do_nothing(
                    index_elements=[PersonalWordTable.user_id, PersonalWordTable.word_id]
                )
            )
            return await self.get_item(
                PersonalWordFilter(user_id=item.user_id, word_id=item.word_id)
            )
