"""Punto de entrada de la aplicación FastAPI."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from .api.routers import (
    admin_router,
    auth_router,
    books_router,
    categories_router,
    health_router,
    jobs_router,
    process_router,
    videos_router,
)
from .core.config import get_settings
from .core.exceptions import AuthError, FBFBaseError, ForbiddenError
from .core.logging import configure_logging, get_logger

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.environment)
    log.info("app_startup", environment=settings.environment)
    yield
    log.info("app_shutdown")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Facebook Books Finder API",
        version="1.0.0",
        docs_url="/docs" if settings.environment == "dev" else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    # ── Rate limiting ──────────────────────────────────────────────────────────
    limiter = Limiter(key_func=get_remote_address)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # ── CORS ──────────────────────────────────────────────────────────────────
    origins = ["*"] if settings.environment == "dev" else [
        # En prod, poner el dominio real del frontend
        "https://storage.googleapis.com",
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ────────────────────────────────────────────────────────────────
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(videos_router)
    app.include_router(books_router)
    app.include_router(categories_router)
    app.include_router(process_router)
    app.include_router(jobs_router)
    app.include_router(admin_router)

    # ── Exception handlers ─────────────────────────────────────────────────────
    @app.exception_handler(AuthError)
    async def auth_error_handler(request: Request, exc: AuthError):
        return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED,
                            content={"detail": str(exc)})

    @app.exception_handler(ForbiddenError)
    async def forbidden_handler(request: Request, exc: ForbiddenError):
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN,
                            content={"detail": str(exc)})

    @app.exception_handler(FBFBaseError)
    async def fbf_error_handler(request: Request, exc: FBFBaseError):
        code = getattr(exc, "status_code", 500)
        return JSONResponse(status_code=code, content={"detail": str(exc)})

    return app


app = create_app()
