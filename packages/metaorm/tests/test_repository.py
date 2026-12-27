from typing import ClassVar
from pydantic import BaseModel
from metaorm import BaseFilter, BaseRepository, BaseTable, Field, RepositoriesContainer, RepositorySettings


class Item(BaseModel):
    id: int
    name: str


class ItemTable(BaseTable[Item], table=True):
    __tablename__ = "test_items"
    item_type: ClassVar = Item
    id: int = Field(primary_key=True)
    name: str

    @classmethod
    def from_item(cls, item):
        return cls(**item.model_dump())

    def to_item(self):
        return Item.model_validate(self, from_attributes=True)


class ItemFilter(BaseFilter):
    id: int | None = None


class Repo(BaseRepository[Item], table=ItemTable, filter_=ItemFilter, dto=Item):
    pass


async def test_crud_and_rollback(tmp_path):
    container = RepositoriesContainer(RepositorySettings(dsn=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"))
    try:
        repo = container.get_repository(Repo)
        await repo.create_tables()
        await repo.create_item(Item(id=1, name="hello"))
        assert (await repo.get_item(ItemFilter(id=1))).name == "hello"
        try:
            async with repo.transaction():
                await repo.update_item(ItemFilter(id=1), name="rolled back")
                raise ValueError("abort")
        except ValueError:
            pass
        assert (await repo.get_item(ItemFilter(id=1))).name == "hello"
        await repo.delete_items(ItemFilter(id=1))
        assert await repo.get_item(ItemFilter(id=1)) is None
    finally:
        await container.close()
