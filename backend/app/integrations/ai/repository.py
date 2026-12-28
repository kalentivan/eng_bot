from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from metaorm import BaseRepository
from sqlalchemy import func, select, update

from backend.app.associations.models import AssociationTable
from backend.app.core.errors import Conflict, RateLimit
from backend.app.core.persistence import IdFilter, insert_for
from backend.app.integrations.ai.models import Generation, GenerationTable
from backend.app.users.models import UserTable
from backend.app.vocabulary.models import PersonalWordTable


class GenerationFilter(IdFilter):
    user_id: UUID | None = None
    word_id: UUID | None = None
    request_id: UUID | None = None
    kind: str | None = None
    status: str | None = None
    cache_key: str | None = None


class GenerationRepository(
    BaseRepository[Generation], table=GenerationTable, filter_=GenerationFilter, dto=Generation
):
    async def reserve(self, item: Generation, daily_limit: int, minute_limit: int):
        async with self.transaction() as session:
            # Блокируем строку пользователя, чтобы резерв квоты был атомарен в PostgreSQL.
            await session.exec(
                select(UserTable.id).where(UserTable.id == item.user_id).with_for_update()
            )
            existing = await self.get_item(
                GenerationFilter(user_id=item.user_id, request_id=item.request_id)
            )
            if existing:
                if (existing.kind, existing.word_id, existing.input_hash) != (
                    item.kind,
                    item.word_id,
                    item.input_hash,
                ):
                    raise Conflict("Идентификатор уже использован для другой генерации")
                return existing, False
            now = datetime.now(UTC)
            for interval, limit in (
                (timedelta(days=1), daily_limit),
                (timedelta(minutes=1), minute_limit),
            ):
                count = await session.exec(
                    select(func.count())
                    .select_from(GenerationTable)
                    .where(
                        GenerationTable.user_id == item.user_id,
                        GenerationTable.created_at >= now - interval,
                    )
                )
                if count.scalar_one() >= limit:
                    raise RateLimit("Лимит генераций исчерпан. Попробуйте позже.")
            await session.exec(insert_for(session, GenerationTable).values(item.model_dump()))
            return item, True

    async def finish(
        self,
        item: Generation,
        *,
        text: str | None = None,
        svg: str | None = None,
        cache_key: str | None = None,
    ):
        async with self.transaction() as session:
            await session.exec(
                update(GenerationTable)
                .where(GenerationTable.id == item.id)
                .values(status="completed", text=text, svg=svg, cache_key=cache_key)
            )
            if item.kind == "image":
                now = datetime.now(UTC)
                values = {
                    "text": text,
                    "image_id": item.id,
                    "image_description": text,
                    "updated_at": now,
                }
                stmt = insert_for(session, AssociationTable).values(
                    id=uuid4(), user_id=item.user_id, word_id=item.word_id, **values
                )
                await session.exec(
                    stmt.on_conflict_do_update(
                        index_elements=[AssociationTable.user_id, AssociationTable.word_id],
                        set_=values,
                    )
                )
                await session.exec(
                    insert_for(session, PersonalWordTable)
                    .values(id=uuid4(), user_id=item.user_id, word_id=item.word_id, created_at=now)
                    .on_conflict_do_nothing(
                        index_elements=[PersonalWordTable.user_id, PersonalWordTable.word_id]
                    )
                )
            return await self.get_item(IdFilter(id=item.id))

    async def fail(self, item: Generation):
        async with self.transaction() as session:
            await session.exec(
                update(GenerationTable)
                .where(GenerationTable.id == item.id, GenerationTable.status == "pending")
                .values(status="failed")
            )
