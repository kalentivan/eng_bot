from fastapi import APIRouter
from app.core.dependencies import ServicesDep, CurrentUser
from app.progress.schemas import Progress

router = APIRouter(prefix="/progress", tags=["progress"])

@router.get("", response_model=Progress)
async def progress(services: ServicesDep, user: CurrentUser):
    return await services.progress.get(user.id)
