from uuid import UUID

from metaorm import BaseRepository
from sqlalchemy import and_, or_, select

from backend.app.associations.models import AssociationTable
from backend.app.core.persistence import IdFilter, insert_for
from backend.app.vocabulary.models import (
    LessonWord,
    LessonWordTable,
    PersonalWord,
    PersonalWordTable,
    PersonalWordView,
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

    async def list_view(self, user_id, offset, limit, search):
        stmt = (
            select(
                WordTable,
                AssociationTable.text,
                AssociationTable.image_id,
                AssociationTable.image_description,
            )
            .join(PersonalWordTable, PersonalWordTable.word_id == WordTable.id)
            .outerjoin(
                AssociationTable,
                and_(AssociationTable.user_id == user_id, AssociationTable.word_id == WordTable.id),
            )
            .where(PersonalWordTable.user_id == user_id)
        )
        if search:
            stmt = stmt.where(
                or_(
                    WordTable.english.icontains(search, autoescape=True),
                    WordTable.russian.icontains(search, autoescape=True),
                )
            )
        async with self.transaction() as session:
            result = await session.exec(
                stmt.order_by(WordTable.english).offset(offset).limit(limit)
            )
            return [
                PersonalWordView(
                    **word.to_item().model_dump(),
                    association_text=text,
                    image_id=image_id,
                    image_description=description,
                )
                for word, text, image_id, description in result.all()
            ]
