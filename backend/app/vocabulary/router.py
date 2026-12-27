from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import CurrentUser, ServicesDep
from backend.app.core.http_schemas import AUTH_RESPONSE, NOT_FOUND_RESPONSE
from backend.app.vocabulary.models import Word

router = APIRouter(
    prefix="/words", tags=["vocabulary"], responses={**AUTH_RESPONSE, **NOT_FOUND_RESPONSE}
)


@router.get("", response_model=list[Word], summary="Список слов")
async def words(
    services: ServicesDep,
    user: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    return await services.vocabulary.list(offset, limit)


@router.get("/{word_id}", response_model=Word, summary="Карточка слова")
async def word(word_id: UUID, services: ServicesDep, user: CurrentUser):
    return await services.vocabulary.get(word_id)
