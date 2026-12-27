from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.associations import router as associations
from app.auth import router as auth
from app.auth.security import InvalidAuth
from app.core import model_registry  # noqa: F401
from app.core.config import Settings
from app.core.errors import Conflict, NotFound
from app.core.logging import configure_logging, logger
from app.core.logging.middleware import RequestLoggingMiddleware
from app.core.persistence import create_container
from app.core.services import Services
from app.courses import router as courses
from app.exercises import router as exercises
from app.integrations.s3 import S3
from app.lessons import router as lessons
from app.progress import router as progress
from app.training import router as training
from app.vocabulary import router as vocabulary


class PublicConfig(BaseModel):
    dev_auth: bool
    ai_enabled: bool
    voice_enabled: bool


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(
        "api",
        level=settings.log_level,
        log_format=settings.log_format,
        health_log_mode=settings.health_log_mode,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with AsyncExitStack() as stack:
            container = create_container(settings.database_url)
            stack.push_async_callback(container.close)
            app.state.container = container
            app.state.services = Services(container)
            app.state.storage = (
                await stack.enter_async_context(S3(settings)) if settings.s3_enabled else None
            )
            logger.bind(s3_enabled=settings.s3_enabled).info("API запущен")
            try:
                yield
            finally:
                logger.info("API завершает работу")

    app = FastAPI(title="English Trainer", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST", "PUT"],
            allow_headers=["Authorization", "Content-Type"],
        )

    app.add_middleware(RequestLoggingMiddleware)

    @app.get("/health", summary="Состояние процесса")
    async def health():
        return {"status": "ok"}

    @app.get("/ready", summary="Готовность базы данных")
    async def ready(request: Request):
        try:
            async with request.app.state.container.transaction() as session:
                await session.exec(text("SELECT 1"))
            if request.app.state.storage is not None:
                await request.app.state.storage.check_bucket()
        except Exception as exc:
            logger.bind(http_path="/ready", status_code=503, error_type=type(exc).__name__).warning(
                "Зависимости API недоступны"
            )
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return {"status": "ok"}

    @app.get("/api/v1/config", response_model=PublicConfig, summary="Доступные возможности")
    async def config():
        return {"dev_auth": settings.dev_auth, "ai_enabled": False, "voice_enabled": False}

    @app.exception_handler(InvalidAuth)
    async def invalid_auth(request: Request, exc: InvalidAuth):
        return JSONResponse(status_code=401, content={"detail": str(exc)})

    @app.exception_handler(NotFound)
    async def not_found(request: Request, exc: NotFound):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(Conflict)
    async def conflict(request: Request, exc: Conflict):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    for module in (auth, courses, lessons, vocabulary, associations, exercises, training, progress):
        app.include_router(module.router, prefix="/api/v1")
    return app
