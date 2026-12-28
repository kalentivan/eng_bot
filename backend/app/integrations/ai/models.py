from datetime import datetime
from typing import ClassVar, Literal
from uuid import UUID

from metaorm import Field
from sqlalchemy import DateTime, UniqueConstraint

from backend.app.core.persistence import DTO, EntityTable


class Generation(DTO):
    user_id: UUID
    word_id: UUID | None = None
    request_id: UUID
    kind: Literal["suggestion", "image", "stt"]
    status: Literal["pending", "completed", "failed"] = "pending"
    input_hash: str
    cache_key: str | None = None
    text: str | None = None
    svg: str | None = None
    created_at: datetime


class GenerationTable(EntityTable[Generation], table=True):
    __tablename__ = "mnemonic_generations"
    __table_args__ = (UniqueConstraint("user_id", "request_id"),)
    dto_type: ClassVar = Generation
    user_id: UUID = Field(foreign_key="users.id", index=True)
    word_id: UUID | None = Field(default=None, foreign_key="words.id")
    request_id: UUID
    kind: str = Field(max_length=16)
    status: str = Field(default="pending", max_length=16)
    input_hash: str = Field(max_length=64)
    cache_key: str | None = Field(default=None, max_length=64, index=True)
    text: str | None = None
    svg: str | None = None
    created_at: datetime = Field(sa_type=DateTime(timezone=True), index=True)
