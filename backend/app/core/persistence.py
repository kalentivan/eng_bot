from typing import ClassVar
from uuid import UUID, uuid4

from metaorm import BaseFilter, BaseTable, Field, RepositoriesContainer, RepositorySettings
from pydantic import BaseModel, ConfigDict


class DTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class EntityTable(BaseTable):
    __abstract__ = True
    dto_type: ClassVar[type[DTO]]
    id: UUID = Field(default_factory=uuid4, primary_key=True)

    @classmethod
    def from_item(cls, item: DTO):
        return cls(**item.model_dump())

    def to_item(self) -> DTO:
        return self.dto_type.model_validate(self, from_attributes=True)


class IdFilter(BaseFilter):
    id: UUID | None = None


def create_container(dsn: str) -> RepositoriesContainer:
    return RepositoriesContainer(
        RepositorySettings(dsn=dsn, database_schema="public", external_pooler=False)
    )


def insert_for(session, table):
    """Атомарный upsert средствами диалекта в транзакции MetaORM."""
    if session.bind.dialect.name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:
        from sqlalchemy.dialects.postgresql import insert
    return insert(table)
