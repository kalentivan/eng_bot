from datetime import datetime
from typing import ClassVar, Literal
from uuid import UUID

from metaorm import Field
from sqlalchemy import JSON, DateTime, UniqueConstraint

from backend.app.core.persistence import DTO, EntityTable


class Exercise(DTO):
    lesson_id: UUID
    position: int
    kind: Literal["choice", "text", "phrase"]
    prompt: str
    options: list[str] = []
    accepted_answers: list[str]
    explanation: str = ""


class ExerciseTable(EntityTable[Exercise], table=True):
    __tablename__ = "exercises"
    __table_args__ = (UniqueConstraint("lesson_id", "position"),)
    dto_type: ClassVar = Exercise
    lesson_id: UUID = Field(foreign_key="lessons.id", index=True)
    position: int
    kind: str = Field(max_length=20)
    prompt: str
    options: list[str] = Field(default_factory=list, sa_type=JSON)
    accepted_answers: list[str] = Field(sa_type=JSON)
    explanation: str = ""


class Attempt(DTO):
    user_id: UUID
    exercise_id: UUID
    request_id: UUID
    answer: str
    correct: bool
    status: Literal["correct", "incorrect", "timeout"] = "incorrect"
    duration_ms: int = 0
    direction: Literal["ru_en", "en_ru", "completion"] = "ru_en"
    correct_answer: str = ""
    created_at: datetime
    explanation: str
    session_id: UUID | None = None


class AttemptTable(EntityTable[Attempt], table=True):
    __tablename__ = "attempts"
    __table_args__ = (UniqueConstraint("user_id", "request_id"),)
    dto_type: ClassVar = Attempt
    user_id: UUID = Field(foreign_key="users.id", index=True)
    exercise_id: UUID = Field(foreign_key="exercises.id", index=True)
    request_id: UUID
    answer: str = Field(max_length=2000)
    correct: bool
    status: str = Field(default="incorrect", max_length=16)
    duration_ms: int = 0
    direction: str = Field(default="ru_en", max_length=16)
    correct_answer: str = ""
    created_at: datetime = Field(sa_type=DateTime(timezone=True))
    explanation: str
    session_id: UUID | None = Field(default=None, foreign_key="training_sessions.id")


class AttemptTicket(DTO):
    user_id: UUID
    exercise_id: UUID
    client_request_id: UUID
    issued_at: datetime
    deadline: datetime
    direction: Literal["ru_en", "en_ru", "completion"]
    session_id: UUID | None = None


class AttemptTicketTable(EntityTable[AttemptTicket], table=True):
    __tablename__ = "attempt_tickets"
    __table_args__ = (UniqueConstraint("user_id", "client_request_id"),)
    dto_type: ClassVar = AttemptTicket
    user_id: UUID = Field(foreign_key="users.id", index=True)
    exercise_id: UUID = Field(foreign_key="exercises.id", index=True)
    client_request_id: UUID
    issued_at: datetime = Field(sa_type=DateTime(timezone=True))
    deadline: datetime = Field(sa_type=DateTime(timezone=True))
    direction: str = Field(max_length=16)
    session_id: UUID | None = Field(default=None, foreign_key="training_sessions.id")
