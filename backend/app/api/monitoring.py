"""GET /health/deep and GET /metrics, for staff only.

Phase: D10

Staff means a logged in member of staff with the health permission. A monitoring program cannot log in, so it may instead send
"Authorization: Bearer <METRICS_TOKEN>" (off while METRICS_TOKEN is empty). The token also works
while the database is down; a login cannot be checked then.
"""

import hmac

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api.deps import get_current_user
from app.core import monitoring
from app.core.config import get_settings
from app.core.database import DbSession
from app.core.errors import ERROR_RESPONSES
from app.core.staff_permissions import Level
from app.modules.admin.dependencies import build_staff_service
from app.modules.auth.dependencies import AuthSvc
from app.modules.auth.exceptions import Forbidden

PROMETHEUS = "text/plain; version=0.0.4; charset=utf-8"


async def monitoring_staff(request: Request, auth: AuthSvc, db: DbSession) -> None:
    token = get_settings().METRICS_TOKEN
    given = request.headers.get("authorization", "")
    if token and hmac.compare_digest(given.encode(), f"Bearer {token}".encode()):
        return
    user = await get_current_user(request, auth)
    access = await build_staff_service(db).access_for(user.id, user.roles)
    if access is None or not access.allows("health", Level.VIEW):
        raise Forbidden


router = APIRouter(
    tags=["health"], dependencies=[Depends(monitoring_staff)], responses=ERROR_RESPONSES
)


@router.get("/health/deep", summary="Database, Redis, queue backlog and migration (staff)")
async def deep() -> JSONResponse:
    found = await monitoring.deep_health()
    return JSONResponse(status_code=503 if found["status"] == "down" else 200, content=found)


@router.get("/metrics", summary="Numbers for Prometheus (staff)", response_class=PlainTextResponse)
async def metrics_page() -> PlainTextResponse:
    return PlainTextResponse(await monitoring.metrics_text(), media_type=PROMETHEUS)
