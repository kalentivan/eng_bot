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
    answer: str = Field(max_length=2000)
    session_id: UUID | None = None


class AttemptView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    request_id: UUID
    exercise_id: UUID
    correct: bool
    status: Literal["correct", "incorrect", "timeout"]
    direction: Literal["ru_en", "en_ru", "completion"]
    duration_ms: int
    correct_answer: str
    answer: str
    explanation: str
    created_at: datetime
    session_id: UUID | None = None


class TicketRequest(BaseModel):
    request_id: UUID
    session_id: UUID | None = None
    direction: Literal["ru_en", "en_ru"] = "ru_en"


class TicketView(BaseModel):
    id: UUID
    exercise_id: UUID
    prompt: str
    options: list[str]
    direction: Literal["ru_en", "en_ru", "completion"]
    deadline: datetime
    remaining_ms: int
