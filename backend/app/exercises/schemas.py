from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ExerciseView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    lesson_id: UUID
    position: int
    kind: Literal["choice", "text", "phrase"]
    prompt: str
    options: list[str]


class AnswerRequest(BaseModel):
    request_id: UUID
    answer: str = Field(min_length=1, max_length=2000)
    session_id: UUID | None = None


class AttemptView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    request_id: UUID
    exercise_id: UUID
    correct: bool
    answer: str
    explanation: str
    created_at: datetime
    session_id: UUID | None = None
