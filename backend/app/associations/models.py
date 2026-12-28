from datetime import datetime
from typing import ClassVar
from uuid import UUID

from metaorm import Field
from sqlalchemy import DateTime, UniqueConstraint

from backend.app.core.persistence import DTO, EntityTable


class Association(DTO):
    user_id: UUID
    word_id: UUID
    text: str
    image_id: UUID | None = None
    image_description: str | None = None
    updated_at: datetime


class AssociationTable(EntityTable[Association], table=True):
    __tablename__ = "associations"
    __table_args__ = (UniqueConstraint("user_id", "word_id"),)
    dto_type: ClassVar = Association
    user_id: UUID = Field(foreign_key="users.id", index=True)
    word_id: UUID = Field(foreign_key="words.id")
    text: str = Field(max_length=2000)
    image_id: UUID | None = Field(default=None, foreign_key="mnemonic_generations.id")
    image_description: str | None = Field(default=None, max_length=2000)
    updated_at: datetime = Field(sa_type=DateTime(timezone=True))
