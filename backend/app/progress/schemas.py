from uuid import UUID

from pydantic import BaseModel


class LessonProgress(BaseModel):
    lesson_id: UUID
    total: int
    correct: int
    completed: bool
    percentage: float


class Progress(BaseModel):
    attempts: int
    correct_attempts: int
    incorrect_attempts: int
    timeout_attempts: int
    accuracy: float
    personal_words: int
    audio_listens: int
    completed_lessons: int
    lessons: list[LessonProgress]
