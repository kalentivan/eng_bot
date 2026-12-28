from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from backend.app.core.dependencies import CurrentUser, ServicesDep
from backend.app.core.http_schemas import AUTH_RESPONSE, NOT_FOUND_RESPONSE
from backend.app.exercises.schemas import ExerciseView
from backend.app.training.models import AudioListen, TrainingSession

router = APIRouter(
    prefix="/training", tags=["training"], responses={**AUTH_RESPONSE, **NOT_FOUND_RESPONSE}
)


class SessionInput(BaseModel):
    mode: Literal["written", "audio"] = "written"


class AudioPhrase(BaseModel):
    exercise_id: UUID
    lesson_id: UUID
    english: str
    russian: str


class ListenInput(BaseModel):
    exercise_id: UUID
    request_id: UUID
    direction: Literal["ru_en", "en_ru"]


@router.post(
    "/sessions", response_model=TrainingSession, status_code=201, summary="Создание тренировки"
)
async def start(services: ServicesDep, user: CurrentUser, body: SessionInput | None = None):
    return await services.training.start(user.id, body.mode if body else "written")


@router.get("/phrases", response_model=list[ExerciseView], summary="Фразы для практики")
async def phrases(services: ServicesDep, user: CurrentUser):
    return await services.exercises.list(kind="phrase")


@router.get("/audio", response_model=list[AudioPhrase], summary="Фразы пассивного аудиотренажёра")
async def audio(services: ServicesDep, user: CurrentUser, lesson_id: UUID | None = None):
    phrases = await services.exercises.list(lesson_id=lesson_id, kind="phrase")
    return [
        AudioPhrase(
            exercise_id=phrase.id,
            lesson_id=phrase.lesson_id,
            english=phrase.accepted_answers[0],
            russian=phrase.prompt,
        )
        for phrase in phrases
    ]


@router.post(
    "/sessions/{session_id}/listens",
    response_model=AudioListen,
    summary="Сохранить прослушивание без оценки ответа",
)
async def listen(session_id: UUID, body: ListenInput, services: ServicesDep, user: CurrentUser):
    exercise = await services.exercises.get(body.exercise_id)
    return await services.training.record_listen(user.id, session_id, exercise, body)
