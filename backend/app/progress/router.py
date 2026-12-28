from fastapi import APIRouter

from backend.app.core.dependencies import CurrentUser, ServicesDep
from backend.app.core.http_schemas import AUTH_RESPONSE
from backend.app.progress.schemas import Progress

router = APIRouter(prefix="/progress", tags=["progress"], responses={**AUTH_RESPONSE})


@router.get("", response_model=Progress, summary="Личный прогресс")
async def progress(services: ServicesDep, user: CurrentUser):
    return await services.progress.get(user.id)
