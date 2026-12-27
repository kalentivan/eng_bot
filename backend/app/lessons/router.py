from uuid import UUID

from fastapi import APIRouter

from app.core.dependencies import CurrentUser, ServicesDep
from app.exercises.schemas import ExerciseView
from app.lessons.models import Lesson

router = APIRouter(prefix="/lessons", tags=["lessons"])


@router.get("", response_model=list[Lesson])
async def lessons(services: ServicesDep, user: CurrentUser, course_id: UUID | None = None):
    return await services.lessons.list(course_id)


@router.get("/{lesson_id}", response_model=Lesson)
async def lesson(lesson_id: UUID, services: ServicesDep, user: CurrentUser):
    return await services.lessons.get(lesson_id)


@router.get("/{lesson_id}/exercises", response_model=list[ExerciseView])
async def exercises(lesson_id: UUID, services: ServicesDep, user: CurrentUser):
    return await services.exercises.list(lesson_id=lesson_id)
