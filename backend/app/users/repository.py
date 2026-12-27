from metaorm import BaseRepository

from backend.app.core.persistence import IdFilter, insert_for
from backend.app.users.models import User, UserTable


class UserRepository(BaseRepository[User], table=UserTable, filter_=IdFilter, dto=User):
    async def resolve(self, user: User, identity: str) -> User:
        async with self.transaction() as session:
            stmt = insert_for(session, UserTable).values(user.model_dump())
            stmt = stmt.on_conflict_do_update(
                index_elements=[getattr(UserTable, identity)], set_={"name": user.name}
            ).returning(UserTable)
            result = await session.exec(stmt)
            return result.scalar_one().to_item()
