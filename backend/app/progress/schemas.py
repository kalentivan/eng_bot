from uuid import UUID

from pydantic import BaseModel


class LessonProgress(BaseModel):
    lesson_id: UUID
    total: int
    correct: int
    completed: bool


class Progress(BaseModel):
    attempts: int
    correct_attempts: int
    completed_lessons: int
    lessons: list[LessonProgress]
