from fastapi import APIRouter

from app.core.dependencies import CurrentUser, ServicesDep
from app.exercises.schemas import ExerciseView
from app.training.models import TrainingSession

router = APIRouter(prefix="/training", tags=["training"])


@router.post("/sessions", response_model=TrainingSession, status_code=201)
async def start(services: ServicesDep, user: CurrentUser):
    return await services.training.start(user.id)


@router.get("/phrases", response_model=list[ExerciseView])
async def phrases(services: ServicesDep, user: CurrentUser):
    return await services.exercises.list(kind="phrase")
