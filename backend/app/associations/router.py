from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Response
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
    image_id: UUID | None = None
    image_description: str | None = None


@router.get("", response_model=AssociationView | None, summary="Личная ассоциация")
async def get(word_id: UUID, services: ServicesDep, user: CurrentUser):
    return await services.associations.get(user.id, word_id)


@router.put("", response_model=AssociationView, summary="Сохранение личной ассоциации")
async def save(word_id: UUID, body: AssociationInput, services: ServicesDep, user: CurrentUser):
    return await services.associations.save(user.id, word_id, body.text)


class GenerationInput(BaseModel):
    request_id: UUID


class ImageInput(GenerationInput):
    description: str = Field(default="", max_length=2000)
    regenerate: bool = False


class GenerationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    text: str | None
    created_at: datetime


@router.get(
    "/suggestions", response_model=list[GenerationView], summary="История предложений ассоциаций"
)
async def suggestions(word_id: UUID, services: ServicesDep, user: CurrentUser):
    return await services.mnemonics.history(user.id, word_id)


@router.post("/suggestions", response_model=GenerationView, summary="Предложить новую ассоциацию")
async def suggest(word_id: UUID, body: GenerationInput, services: ServicesDep, user: CurrentUser):
    return await services.mnemonics.generate(user.id, word_id, body.request_id, "suggestion")


@router.post(
    "/image", response_model=GenerationView, summary="Создать и сохранить персональную иллюстрацию"
)
async def image(word_id: UUID, body: ImageInput, services: ServicesDep, user: CurrentUser):
    return await services.mnemonics.generate(
        user.id, word_id, body.request_id, "image", body.description, body.regenerate
    )


image_router = APIRouter(prefix="/images", tags=["associations"])


@image_router.get(
    "/{image_id}",
    response_class=Response,
    responses={
        200: {"content": {"image/svg+xml": {"schema": {"type": "string", "format": "binary"}}}}
    },
    summary="Приватная безопасная иллюстрация",
)
async def get_image(image_id: UUID, services: ServicesDep, user: CurrentUser):
    svg = await services.mnemonics.image(user.id, image_id)
    return Response(
        svg,
        media_type="image/svg+xml",
        headers={
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=86400",
        },
    )
