from datetime import datetime
from typing import ClassVar
from uuid import UUID

from metaorm import Field
from sqlalchemy import DateTime

from backend.app.core.persistence import DTO, EntityTable


class TrainingSession(DTO):
    user_id: UUID
    created_at: datetime


class TrainingSessionTable(EntityTable[TrainingSession], table=True):
    __tablename__ = "training_sessions"
    dto_type: ClassVar = TrainingSession
    user_id: UUID = Field(foreign_key="users.id", index=True)
    created_at: datetime = Field(sa_type=DateTime(timezone=True))
