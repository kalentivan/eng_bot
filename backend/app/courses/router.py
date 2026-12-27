from fastapi import APIRouter

from app.core.dependencies import CurrentUser, ServicesDep
from app.core.http_schemas import AUTH_RESPONSE
from app.courses.models import Course

router = APIRouter(prefix="/courses", tags=["courses"], responses={**AUTH_RESPONSE})


@router.get("", response_model=list[Course], summary="Список курсов")
async def courses(services: ServicesDep, user: CurrentUser):
    return await services.courses.list()
