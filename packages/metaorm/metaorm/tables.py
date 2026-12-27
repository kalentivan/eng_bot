from typing import Any, Self

from pydantic import BaseModel
from sqlmodel import SQLModel


class BaseTable[ItemType: BaseModel](SQLModel):
    @classmethod
    def from_item(cls, item: ItemType) -> Self:
        raise NotImplementedError

    def to_item(self) -> ItemType:
        raise NotImplementedError

    def to_values(self) -> dict[str, Any]:
        values: dict[str, Any] = {}
        from sqlalchemy import inspect
        mapper = inspect(type(self))
        for column in self.__table__.columns:
            attribute = mapper.get_property_by_column(column).key
            value = getattr(self, attribute)
            # Explicit NULL suppresses a database-side default. Leave such
            # columns out of INSERT values so the database can generate them.
            if value is None and (
                    column.server_default is not None
                    or (column.primary_key and column.autoincrement in (True, "auto"))
            ):
                continue
            values[attribute] = value
        return values
