from fastapi import APIRouter

from backend.app.core.dependencies import CurrentUser, ServicesDep
from backend.app.core.http_schemas import AUTH_RESPONSE, NOT_FOUND_RESPONSE
from backend.app.exercises.schemas import ExerciseView
from backend.app.training.models import TrainingSession

router = APIRouter(
    prefix="/training", tags=["training"], responses={**AUTH_RESPONSE, **NOT_FOUND_RESPONSE}
)


@router.post(
    "/sessions", response_model=TrainingSession, status_code=201, summary="Создание тренировки"
)
async def start(services: ServicesDep, user: CurrentUser):
    return await services.training.start(user.id)


@router.get("/phrases", response_model=list[ExerciseView], summary="Фразы для практики")
async def phrases(services: ServicesDep, user: CurrentUser):
    return await services.exercises.list(kind="phrase")
