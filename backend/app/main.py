"""Creates the FastAPI app, adds middleware, mounts /api/v1.

Phase: 1
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text

from app.api.admin_gate import AdminGateMiddleware
from app.api.deps import undeclared_admin_routes
from app.api.monitoring import router as monitoring_router
from app.api.v1.router import api_router
from app.core import database, metrics
from app.core.config import get_settings
from app.core.database import engine
from app.core.errors import ERROR_RESPONSES, register_exception_handlers
from app.core.http_security import CsrfMiddleware, SecurityHeadersMiddleware
from app.core.logging import RequestIdMiddleware, configure_logging, configure_sentry
from app.core.monitoring import VERSION
from app.core.redis import close_redis
from app.event_handlers import register_all
from app.modules.admin.staff_dependencies import build_access_service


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


async def _check_admin_address() -> None:
    """Gives a fresh install its private address, and says loudly if it is a guessable one."""
    try:
        async with database.SessionLocal() as session:
            await build_access_service(session).check_at_start()
            await session.commit()
    except Exception:
        # no database yet: the shop starts all the same, and the gate tries again at each call
        logging.getLogger("freya.admin_access").warning("the admin address could not be checked")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    def gauges() -> dict[str, float]:
        return metrics.pool_gauges(database.engine.pool)

    await _check_admin_address()
    writer = asyncio.create_task(metrics.flush_forever(gauges))
    yield
    writer.cancel()
    with suppress(asyncio.CancelledError):
        await writer
    await metrics.flush()  # what was counted since the last time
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
    # Added last = runs first: nothing, not even a log line, sees a request before the gate.
    app.add_middleware(AdminGateMiddleware)
    register_exception_handlers(app)
    register_all()
    app.include_router(api_router, prefix="/api/v1", responses=ERROR_RESPONSES)

    app.include_router(monitoring_router)

    open_admin = undeclared_admin_routes(app.routes)
    if open_admin:
        raise RuntimeError("admin routes without a permission: " + ", ".join(open_admin))

    # fast, and no database: this is the one for load balancers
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
