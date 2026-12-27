from uuid import UUID

from metaorm import BaseRepository

from backend.app.associations.models import Association, AssociationTable
from backend.app.core.persistence import IdFilter, insert_for


class AssociationFilter(IdFilter):
    user_id: UUID | None = None
    word_id: UUID | None = None


class AssociationRepository(
    BaseRepository[Association], table=AssociationTable, filter_=AssociationFilter, dto=Association
):
    async def save(self, item: Association) -> Association:
        async with self.transaction() as session:
            stmt = insert_for(session, AssociationTable).values(item.model_dump())
            stmt = stmt.on_conflict_do_update(
                index_elements=[AssociationTable.user_id, AssociationTable.word_id],
                set_={"text": item.text, "updated_at": item.updated_at},
            ).returning(AssociationTable)
            result = await session.exec(stmt)
            return result.scalar_one().to_item()
