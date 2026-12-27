from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.core.config import Settings
from app.core import model_registry  # noqa: F401
from app.core.persistence import create_container
from app.core.services import Services
from app.core.errors import Conflict, NotFound
from app.auth import router as auth
from app.courses import router as courses
from app.lessons import router as lessons
from app.vocabulary import router as vocabulary
from app.associations import router as associations
from app.exercises import router as exercises
from app.training import router as training
from app.progress import router as progress

def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        container = create_container(settings.database_url)
        app.state.container = container
        app.state.services = Services(container)
        try:
            yield
        finally:
            await container.close()

    app = FastAPI(title="English Trainer", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    if settings.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                           allow_methods=["GET", "POST", "PUT"], allow_headers=["Authorization", "Content-Type"])

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/ready")
    async def ready(request: Request):
        try:
            async with request.app.state.container.transaction() as session:
                await session.execute(text("SELECT 1"))
        except Exception:
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return {"status": "ok"}

    @app.get("/api/v1/config")
    async def config():
        return {"dev_auth": settings.dev_auth, "ai_enabled": False, "voice_enabled": False}

    @app.exception_handler(NotFound)
    async def not_found(request: Request, exc: NotFound):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(Conflict)
    async def conflict(request: Request, exc: Conflict):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    for module in (auth, courses, lessons, vocabulary, associations, exercises, training, progress):
        app.include_router(module.router, prefix="/api/v1")
    return app
