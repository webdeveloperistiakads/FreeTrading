"""Creates the FastAPI app, adds middleware, mounts /api/v1.

Phase: 1
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import engine
from app.core.errors import ERROR_RESPONSES, register_exception_handlers
from app.core.http_security import CsrfMiddleware, SecurityHeadersMiddleware
from app.core.logging import RequestIdMiddleware, configure_logging, configure_sentry
from app.core.redis import close_redis
from app.modules.auth.events import register_event_handlers

VERSION = "0.1.0"


async def _check_database() -> str:
    try:
        async with engine.connect() as conn:
            await asyncio.wait_for(conn.execute(text("SELECT 1")), timeout=2)
        return "ok"
    except Exception:
        return "down"


async def _check_redis() -> str:
    client = Redis.from_url(get_settings().REDIS_URL, socket_connect_timeout=1, socket_timeout=1)
    try:
        await client.ping()
        return "ok"
    except Exception:
        return "down"
    finally:
        await client.aclose()


async def _check_http(url: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=1) as http:
            response = await http.get(url)
        return "ok" if response.status_code < 500 else "down"
    except Exception:
        return "down"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await close_redis()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.DEBUG)
    configure_sentry(settings.SENTRY_DSN, settings.ENV)
    is_dev = settings.ENV == "development"

    app = FastAPI(
        title="Freya Trading API",
        lifespan=lifespan,
        version=VERSION,
        docs_url="/docs" if is_dev else None,
        redoc_url=None,
        openapi_url="/openapi.json" if is_dev else None,
    )
    # Added first = runs last (closest to the routes).
    app.add_middleware(CsrfMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)
    register_event_handlers()
    app.include_router(api_router, prefix="/api/v1", responses=ERROR_RESPONSES)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": VERSION}

    @app.get("/health/ready", tags=["health"])
    async def ready() -> JSONResponse:
        """Database and Redis must be up. Search and storage are reported only."""
        s = get_settings()
        database, redis, meili, storage = await asyncio.gather(
            _check_database(),
            _check_redis(),
            _check_http(f"{s.MEILI_URL}/health"),
            _check_http(f"{s.S3_ENDPOINT}/minio/health/live")
            if s.STORAGE_BACKEND == "s3"
            else asyncio.sleep(0, "skipped"),
        )
        checks = {"database": database, "redis": redis, "meilisearch": meili, "storage": storage}
        ready_now = database == "ok" and redis == "ok"
        return JSONResponse(
            status_code=200 if ready_now else 503,
            content={
                "status": "ready" if ready_now else "not_ready",
                "version": VERSION,
                "checks": checks,
            },
        )

    return app


app = create_app()
