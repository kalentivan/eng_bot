from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from backend.app.core.dependencies import CurrentUser, ServicesDep

router = APIRouter(prefix="/speech", tags=["speech"])
AUDIO = {200: {"content": {"audio/wav": {"schema": {"type": "string", "format": "binary"}}}}}


async def render(request: Request, text: str, language: str):
    tts = request.app.state.tts
    if tts is None:
        raise HTTPException(503, "Озвучка пока недоступна")
    try:
        data = await tts.audio(text, language)
    except Exception as exc:
        raise HTTPException(503, "Не удалось озвучить. Попробуйте ещё раз.") from exc
    return Response(
        data, media_type="audio/wav", headers={"Cache-Control": "private, max-age=86400"}
    )


@router.get("/words/{word_id}", response_class=Response, responses=AUDIO, summary="Озвучить слово")
async def word(word_id: UUID, request: Request, services: ServicesDep, user: CurrentUser):
    word = await services.vocabulary.get(word_id)
    return await render(request, word.english, "en")


@router.get(
    "/phrases/{exercise_id}",
    response_class=Response,
    responses=AUDIO,
    summary="Озвучить сторону фразы",
)
async def phrase(
    exercise_id: UUID,
    request: Request,
    services: ServicesDep,
    user: CurrentUser,
    language: Literal["ru", "en"] = "en",
):
    exercise = await services.exercises.get(exercise_id)
    if exercise.kind != "phrase":
        raise HTTPException(404, "Фраза не найдена")
    text = exercise.prompt if language == "ru" else exercise.accepted_answers[0]
    return await render(request, text, language)


class TranscriptView(BaseModel):
    text: str


@router.post("/transcribe", response_model=TranscriptView, summary="Диктовка личной ассоциации")
async def transcribe(request: Request, services: ServicesDep, user: CurrentUser, request_id: UUID):
    if request.app.state.stt is None:
        raise HTTPException(503, "Диктовка пока недоступна")
    mime = request.headers.get("content-type", "").split(";")[0]
    if mime not in {"audio/webm", "audio/ogg", "audio/mp4", "audio/wav"}:
        raise HTTPException(415, "Неподдерживаемый формат аудио")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 3 * 1024 * 1024:
            raise HTTPException(413, "Запись слишком большая")
    if not data:
        raise HTTPException(422, "Запись пуста")
    return TranscriptView(
        text=await services.mnemonics.transcribe(
            user.id, request_id, request.app.state.stt, bytes(data), mime
        )
    )
