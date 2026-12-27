from uuid import UUID

from metaorm import BaseRepository

from backend.app.core.persistence import IdFilter, insert_for
from backend.app.training.models import (
    AudioListen,
    AudioListenTable,
    TrainingSession,
    TrainingSessionTable,
)


class TrainingSessionFilter(IdFilter):
    user_id: UUID | None = None


class TrainingSessionRepository(
    BaseRepository[TrainingSession],
    table=TrainingSessionTable,
    filter_=TrainingSessionFilter,
    dto=TrainingSession,
):
    pass


class AudioListenFilter(IdFilter):
    user_id: UUID | None = None
    request_id: UUID | None = None


class AudioListenRepository(
    BaseRepository[AudioListen], table=AudioListenTable, filter_=AudioListenFilter, dto=AudioListen
):
    async def record(self, item: AudioListen):
        async with self.transaction() as session:
            await session.exec(
                insert_for(session, AudioListenTable)
                .values(item.model_dump())
                .on_conflict_do_nothing(
                    index_elements=[AudioListenTable.user_id, AudioListenTable.request_id]
                )
            )
            return await self.get_item(
                AudioListenFilter(user_id=item.user_id, request_id=item.request_id)
            )
