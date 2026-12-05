"""Admin: who am I, the audit log, reports and CSV exports. Each route names its permission.

The other admin endpoints live in their own modules (admin_router.py).

Phase: 2 (ping), 6
"""

import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response

from app.api.deps import Access, AnyStaff, StaffNow, may
from app.core.pagination import CursorPage
from app.core.security import (
    STAFF_COOKIE,
    STAFF_CSRF_COOKIE,
    set_staff_cookie,
    set_staff_csrf_cookie,
    staff_cookie_paths,
)
from app.core.staff_permissions import StaffRole, navigation
from app.modules.admin.dependencies import get_admin_service, get_audit_reader, get_reports_service
from app.modules.admin.reports_service import ReportsService
from app.modules.admin.schemas import AuditLogOut, NavItemOut, ReportSummary, Staff, StaffMeOut
from app.modules.admin.service import AdminService
from app.modules.admin.staff_dependencies import AccessControl

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.

Audit = Annotated[AdminService, Depends(get_audit_reader)]
Reports = Annotated[ReportsService, Depends(get_reports_service)]
Since = Annotated[date | None, Query(alias="from")]
Until = Annotated[date | None, Query(alias="to")]


@router.get("/ping", summary="Check that I am an admin")
async def ping(staff: Annotated[Staff, may("health")]) -> dict[str, str]:
    return {"status": "ok", "role": staff.role, "user_id": str(staff.user_id)}


@router.get("/me", response_model=StaffMeOut, summary="Me as staff: role, permissions, navigation")
async def me(
    request: Request,
    response: Response,
    staff: AnyStaff,
    now: StaffNow,
    access: Access,
    control: AccessControl,
) -> StaffMeOut:
    assert access is not None  # noqa: S101  (AnyStaff has refused everybody else)
    user = now.user
    # Write the cookies again at the addresses of today: after the link was changed, the new
    # sign-in page calls this and the session carries on there without signing in again.
    paths = staff_cookie_paths(request)
    token = request.cookies.get(STAFF_COOKIE)
    if token:
        set_staff_cookie(response, token, paths)
    csrf = request.cookies.get(STAFF_CSRF_COOKIE)
    if csrf:
        set_staff_csrf_cookie(response, csrf, paths)
    row = await control.row()
    return StaffMeOut(
        id=user.id,
        name=user.name,
        role=access.role,
        status=access.status,
        owner=access.role is StaffRole.OWNER,
        two_factor=not access.must_set_up_2fa,
        must_set_up_2fa=access.must_set_up_2fa,
        permissions={key: level.word for key, level in access.permissions.items()},
        nav=[
            NavItemOut(group=group, id=item, label=label)
            for group, item, label in navigation(access.permissions)
        ],
        link_changed_at=row.changed_at if control.notice_for(row, now.session) else None,
    )


class AuditFilters:
    def __init__(
        self,
        actor: uuid.UUID | None = None,
        entity_type: Annotated[str | None, Query(max_length=80)] = None,
        entity_id: Annotated[str | None, Query(max_length=64)] = None,
        action: Annotated[str | None, Query(max_length=80)] = None,
        since: Since = None,
        until: Until = None,
    ) -> None:
        self.values: dict[str, Any] = {
            "actor_user_id": actor,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "since": since,
            "until": until,
        }


Filters = Annotated[AuditFilters, Depends()]


@router.get("/audit", response_model=CursorPage[AuditLogOut], summary="Who did what, newest first")
@router.get(
    "/audit-logs",
    response_model=CursorPage[AuditLogOut],
    summary="The older address of /audit",
    deprecated=True,
)
async def audit_logs(
    staff: Annotated[Staff, may("audit")],
    service: Audit,
    filters: Filters,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[AuditLogOut]:
    return await service.audit_page(**filters.values, cursor=cursor, limit=limit)


@router.get("/audit/export.csv", summary="The audit log as CSV (the export is itself logged)")
async def audit_export(
    staff: Annotated[Staff, may("audit")],
    service: Annotated[AdminService, Depends(get_admin_service)],
    filters: Filters,
) -> Response:
    return _csv("audit-log", await service.audit_export(staff, **filters.values))


@router.get(
    "/reports/summary", response_model=ReportSummary, summary="Orders, sales and commission"
)
async def summary(
    staff: Annotated[Staff, may("reports")],
    service: Reports,
    since: Since = None,
    until: Until = None,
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
    staff: Annotated[Staff, may("reports")],
    service: Reports,
    since: Since = None,
    until: Until = None,
) -> Response:
    return _csv("freya-orders", await service.orders_csv(since, until))


@router.get("/reports/ledger.csv", response_class=Response, summary="Ledger entries as CSV")
async def ledger_csv(
    staff: Annotated[Staff, may("reports")],
    service: Reports,
    since: Since = None,
    until: Until = None,
) -> Response:
    return _csv("freya-ledger", await service.ledger_csv(since, until))
