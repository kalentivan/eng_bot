from uuid import UUID

from metaorm import BaseRepository

from backend.app.core.persistence import IdFilter, insert_for
from backend.app.exercises.models import Attempt, AttemptTable, Exercise, ExerciseTable


class ExerciseFilter(IdFilter):
    lesson_id: UUID | None = None
    kind: str | None = None


class ExerciseRepository(
    BaseRepository[Exercise], table=ExerciseTable, filter_=ExerciseFilter, dto=Exercise
):
    pass


class AttemptFilter(IdFilter):
    user_id: UUID | None = None
    request_id: UUID | None = None


class AttemptRepository(
    BaseRepository[Attempt], table=AttemptTable, filter_=AttemptFilter, dto=Attempt
):
    async def record(self, item: Attempt) -> Attempt:
        async with self.transaction() as session:
            stmt = insert_for(session, AttemptTable).values(item.model_dump())
            stmt = stmt.on_conflict_do_nothing(
                index_elements=[AttemptTable.user_id, AttemptTable.request_id]
            )
            await session.exec(stmt)
            result = await self.get_item(
                AttemptFilter(user_id=item.user_id, request_id=item.request_id)
            )
            assert result is not None
            return result
