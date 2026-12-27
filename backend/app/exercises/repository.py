from uuid import UUID

from metaorm import BaseRepository

from backend.app.core.persistence import IdFilter, insert_for
from backend.app.exercises.models import (
    Attempt,
    AttemptTable,
    AttemptTicket,
    AttemptTicketTable,
    Exercise,
    ExerciseTable,
)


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


class AttemptTicketFilter(IdFilter):
    user_id: UUID | None = None
    client_request_id: UUID | None = None


class AttemptTicketRepository(
    BaseRepository[AttemptTicket],
    table=AttemptTicketTable,
    filter_=AttemptTicketFilter,
    dto=AttemptTicket,
):
    async def issue(self, ticket: AttemptTicket):
        async with self.transaction() as session:
            await session.exec(
                insert_for(session, AttemptTicketTable)
                .values(ticket.model_dump())
                .on_conflict_do_nothing(
                    index_elements=[
                        AttemptTicketTable.user_id,
                        AttemptTicketTable.client_request_id,
                    ]
                )
            )
            return await self.get_item(
                AttemptTicketFilter(
                    user_id=ticket.user_id, client_request_id=ticket.client_request_id
                )
            )
