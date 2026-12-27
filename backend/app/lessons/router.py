from uuid import UUID

from fastapi import APIRouter

from backend.app.core.dependencies import CurrentUser, ServicesDep
from backend.app.core.http_schemas import AUTH_RESPONSE, NOT_FOUND_RESPONSE
from backend.app.exercises.schemas import ExerciseView
from backend.app.lessons.models import Lesson
from backend.app.vocabulary.models import Word

router = APIRouter(
    prefix="/lessons", tags=["lessons"], responses={**AUTH_RESPONSE, **NOT_FOUND_RESPONSE}
)


@router.get("", response_model=list[Lesson], summary="Список уроков")
async def lessons(services: ServicesDep, user: CurrentUser, course_id: UUID | None = None):
    return await services.lessons.list(course_id)


@router.get("/{lesson_id}", response_model=Lesson, summary="Учебные блоки урока")
async def lesson(lesson_id: UUID, services: ServicesDep, user: CurrentUser):
    return await services.lessons.get(lesson_id)


@router.get("/{lesson_id}/exercises", response_model=list[ExerciseView], summary="Упражнения урока")
async def exercises(lesson_id: UUID, services: ServicesDep, user: CurrentUser):
    return await services.exercises.list(lesson_id=lesson_id)


@router.get("/{lesson_id}/words", response_model=list[Word], summary="Словарь урока")
async def words(lesson_id: UUID, services: ServicesDep, user: CurrentUser):
    await services.lessons.get(lesson_id)
    return await services.vocabulary.for_lesson(lesson_id)
