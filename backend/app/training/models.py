from datetime import datetime
from typing import ClassVar, Literal
from uuid import UUID

from metaorm import Field
from sqlalchemy import DateTime, UniqueConstraint

from backend.app.core.persistence import DTO, EntityTable


class TrainingSession(DTO):
    user_id: UUID
    created_at: datetime
    mode: Literal["written", "audio"] = "written"


class TrainingSessionTable(EntityTable[TrainingSession], table=True):
    __tablename__ = "training_sessions"
    dto_type: ClassVar = TrainingSession
    user_id: UUID = Field(foreign_key="users.id", index=True)
    created_at: datetime = Field(sa_type=DateTime(timezone=True))
    mode: str = Field(default="written", max_length=16)


class AudioListen(DTO):
    user_id: UUID
    session_id: UUID
    exercise_id: UUID
    request_id: UUID
    direction: Literal["ru_en", "en_ru"]
    created_at: datetime


class AudioListenTable(EntityTable[AudioListen], table=True):
    __tablename__ = "audio_listens"
    __table_args__ = (UniqueConstraint("user_id", "request_id"),)
    dto_type: ClassVar = AudioListen
    user_id: UUID = Field(foreign_key="users.id", index=True)
    session_id: UUID = Field(foreign_key="training_sessions.id")
    exercise_id: UUID = Field(foreign_key="exercises.id")
    request_id: UUID
    direction: str = Field(max_length=16)
    created_at: datetime = Field(sa_type=DateTime(timezone=True))
