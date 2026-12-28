from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from backend.app.associations import router as associations
from backend.app.auth import router as auth
from backend.app.auth import web_login
from backend.app.auth.security import InvalidAuth
from backend.app.billing import router as billing
from backend.app.core import model_registry  # noqa: F401
from backend.app.core.config import Settings
from backend.app.core.dependencies import require_access
from backend.app.core.errors import (
    Conflict,
    NotFound,
    ProviderUnavailable,
    RateLimit,
    SubscriptionRequired,
)
from backend.app.core.http_schemas import ErrorResponse
from backend.app.core.logging import configure_logging, logger
from backend.app.core.logging.middleware import RequestLoggingMiddleware
from backend.app.core.persistence import create_container
from backend.app.core.services import Services
from backend.app.courses import router as courses
from backend.app.exercises import router as exercises
from backend.app.integrations.ai.provider import FakeMnemonicProvider, LiteLLMMnemonicProvider
from backend.app.integrations.llm.service import LLMService
from backend.app.integrations.s3 import S3
from backend.app.integrations.speech import router as speech
from backend.app.integrations.speech.local_stt import LocalSTTProvider
from backend.app.integrations.speech.provider import EspeakProvider
from backend.app.integrations.speech.service import TTSService
from backend.app.lessons import router as lessons
from backend.app.progress import router as progress
from backend.app.training import router as training
from backend.app.vocabulary import router as vocabulary


class PublicConfig(BaseModel):
    dev_auth: bool
    ai_enabled: bool
    ai_demo: bool
    stt_enabled: bool
    voice_enabled: bool
    tts_enabled: bool
    written_limit_seconds: int
    web_login_enabled: bool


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
            provider = (
                FakeMnemonicProvider()
                if settings.ai_provider == "demo"
                else LiteLLMMnemonicProvider(
                    LLMService(
                        settings.litellm_base_url,
                        settings.litellm_master_key.get_secret_value(),
                        settings.llm_model,
                    )
                )
                if settings.ai_provider == "litellm"
                else None
            )
            app.state.services = Services(
                container,
                settings.written_limit_seconds,
                provider,
                settings.ai_daily_limit,
                settings.ai_minute_limit,
                settings.billing_enabled,
                settings.billing_test_mode,
            )
            app.state.stt = (
                LocalSTTProvider(settings.stt_model_path) if settings.stt_enabled else None
            )
            if app.state.stt is not None:
                stack.callback(app.state.stt.close)
            app.state.storage = (
                await stack.enter_async_context(S3(settings)) if settings.s3_enabled else None
            )
            app.state.tts = (
                TTSService(EspeakProvider(), app.state.storage) if settings.tts_enabled else None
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
    async def config(request: Request):
        return {
            "dev_auth": settings.dev_auth,
            "ai_enabled": settings.ai_provider != "disabled",
            "ai_demo": settings.ai_provider == "demo",
            "stt_enabled": settings.stt_enabled,
            "voice_enabled": False,
            "tts_enabled": settings.tts_enabled,
            "written_limit_seconds": settings.written_limit_seconds,
            "web_login_enabled": bool(
                settings.billing_web_origin
                and settings.telegram_login_client_id
                and request.headers.get("host")
                == settings.billing_web_origin.removeprefix("https://")
            ),
        }

    @app.exception_handler(InvalidAuth)
    async def invalid_auth(request: Request, exc: InvalidAuth):
        return JSONResponse(status_code=401, content={"detail": str(exc)})

    @app.exception_handler(NotFound)
    async def not_found(request: Request, exc: NotFound):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(Conflict)
    async def conflict(request: Request, exc: Conflict):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(RateLimit)
    async def rate_limit(request: Request, exc: RateLimit):
        return JSONResponse(status_code=429, content={"detail": str(exc)})

    @app.exception_handler(ProviderUnavailable)
    async def provider_unavailable(request: Request, exc: ProviderUnavailable):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(SubscriptionRequired)
    async def subscription_required(request: Request, exc: SubscriptionRequired):
        return JSONResponse(status_code=402, content={"detail": str(exc)})

    access = [Depends(require_access)]
    paywall = {402: {"model": ErrorResponse, "description": "Срок доступа истёк"}}
    app.include_router(
        associations.image_router, prefix="/api/v1", dependencies=access, responses=paywall
    )
    for module in (auth, web_login, billing, progress):
        app.include_router(module.router, prefix="/api/v1")
    for module in (courses, lessons, vocabulary, associations, exercises, training, speech):
        app.include_router(module.router, prefix="/api/v1", dependencies=access, responses=paywall)
    return app
