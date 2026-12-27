from uuid import UUID

from fastapi import APIRouter

from backend.app.core.dependencies import CurrentUser, ServicesDep
from backend.app.core.http_schemas import AUTH_RESPONSE, CONFLICT_RESPONSE, NOT_FOUND_RESPONSE
from backend.app.exercises.schemas import AnswerRequest, AttemptView, TicketRequest, TicketView

router = APIRouter(
    prefix="/exercises",
    tags=["exercises"],
    responses={**AUTH_RESPONSE, **NOT_FOUND_RESPONSE, **CONFLICT_RESPONSE},
)


@router.post(
    "/{exercise_id}/ticket",
    response_model=TicketView,
    summary="Выдать задание с серверным дедлайном",
)
async def issue(exercise_id: UUID, body: TicketRequest, services: ServicesDep, user: CurrentUser):
    return await services.exercises.issue(user.id, exercise_id, body)


@router.post(
    "/{exercise_id}/attempts", response_model=AttemptView, summary="Проверка и сохранение ответа"
)
async def answer(exercise_id: UUID, body: AnswerRequest, services: ServicesDep, user: CurrentUser):
    return await services.exercises.answer(user.id, exercise_id, body)
