from datetime import datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.dependencies import CurrentUser, ServicesDep
from backend.app.core.http_schemas import AUTH_RESPONSE, NOT_FOUND_RESPONSE

router = APIRouter(
    prefix="/words/{word_id}/association",
    tags=["associations"],
    responses={**AUTH_RESPONSE, **NOT_FOUND_RESPONSE},
)


class AssociationInput(BaseModel):
    text: str = Field(max_length=2000)


class AssociationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    word_id: UUID
    text: str
    updated_at: datetime


@router.get("", response_model=AssociationView | None, summary="Личная ассоциация")
async def get(word_id: UUID, services: ServicesDep, user: CurrentUser):
    return await services.associations.get(user.id, word_id)


@router.put("", response_model=AssociationView, summary="Сохранение личной ассоциации")
async def save(word_id: UUID, body: AssociationInput, services: ServicesDep, user: CurrentUser):
    return await services.associations.save(user.id, word_id, body.text)
