"""Admin: who am I, the audit log, reports and CSV exports. Admins only.

The other admin endpoints live in their own modules (admin_router.py).

Phase: 2 (ping), 6
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import AdminStaff, AdminUser
from app.core.pagination import CursorPage
from app.modules.admin.dependencies import get_admin_service, get_reports_service
from app.modules.admin.reports_service import ReportsService
from app.modules.admin.schemas import AuditLogOut, ReportSummary
from app.modules.admin.service import AdminService

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.

Audit = Annotated[AdminService, Depends(get_admin_service)]
Reports = Annotated[ReportsService, Depends(get_reports_service)]
Since = Annotated[date | None, Query(alias="from")]
Until = Annotated[date | None, Query(alias="to")]


@router.get("/ping", summary="Check that I am an admin")
async def ping(user: AdminUser) -> dict[str, str]:
    return {"status": "ok", "role": "admin", "user_id": str(user.id)}


@router.get(
    "/audit-logs", response_model=CursorPage[AuditLogOut], summary="Who did what, newest first"
)
async def audit_logs(
    staff: AdminStaff,
    service: Audit,
    actor: uuid.UUID | None = None,
    entity_type: Annotated[str | None, Query(max_length=80)] = None,
    entity_id: Annotated[str | None, Query(max_length=64)] = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    since: Since = None,
    until: Until = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[AuditLogOut]:
    return await service.audit_page(
        actor_user_id=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        since=since,
        until=until,
        cursor=cursor,
        limit=limit,
    )


@router.get(
    "/reports/summary", response_model=ReportSummary, summary="Orders, sales and commission"
)
async def summary(
    staff: AdminStaff, service: Reports, since: Since = None, until: Until = None
) -> ReportSummary:
    return await service.summary(since, until)


def _csv(name: str, text: str) -> Response:
    return Response(
        content=text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{name}.csv"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/reports/orders.csv", response_class=Response, summary="Orders as CSV")
async def orders_csv(
    staff: AdminStaff, service: Reports, since: Since = None, until: Until = None
) -> Response:
    return _csv("freya-orders", await service.orders_csv(since, until))


@router.get("/reports/ledger.csv", response_class=Response, summary="Ledger entries as CSV")
async def ledger_csv(
    staff: AdminStaff, service: Reports, since: Since = None, until: Until = None
) -> Response:
    return _csv("freya-ledger", await service.ledger_csv(since, until))
