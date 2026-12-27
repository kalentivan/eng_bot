from fastapi import APIRouter
from app.core.dependencies import ServicesDep, CurrentUser
from app.courses.models import Course

router = APIRouter(prefix="/courses", tags=["courses"])

@router.get("", response_model=list[Course])
async def courses(services: ServicesDep, user: CurrentUser):
    return await services.courses.list()
