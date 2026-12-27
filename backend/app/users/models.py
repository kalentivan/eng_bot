from typing import ClassVar

from metaorm import Field
from sqlalchemy import BigInteger

from backend.app.core.persistence import DTO, EntityTable


class User(DTO):
    telegram_id: int | None = None
    dev_key: str | None = None
    name: str


class UserTable(EntityTable[User], table=True):
    __tablename__ = "users"
    dto_type: ClassVar = User
    telegram_id: int | None = Field(default=None, unique=True, sa_type=BigInteger)
    dev_key: str | None = Field(default=None, unique=True, max_length=36)
    name: str = Field(max_length=128)
