"""Access and security, under /admin/access. The owner and nobody else.

Phase: admin 3
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import Access, StaffNow, require_permission
from app.core.security import (
    STAFF_COOKIE,
    STAFF_CSRF_COOKIE,
    set_staff_cookie,
    set_staff_csrf_cookie,
    staff_cookie_paths,
)
from app.core.staff_permissions import StaffRole
from app.modules.admin.access_schemas import (
    AccessOut,
    AllowListAddIn,
    AllowListOut,
    AllowListRemoveIn,
    AllowListSwitchIn,
    ChangePathIn,
    LinkOut,
)
from app.modules.admin.exceptions import AccessOwnerOnly
from app.modules.admin.schemas import Staff
from app.modules.admin.staff_dependencies import AccessControl, StaffSignIn
from app.modules.admin.staff_schemas import SessionSettings, SessionSettingsIn


def owner(level: str = "view", *, step_up: bool = False) -> Any:
    """The access permission, and on top of it the owner flag: no override can open this to
    anybody else."""
    permission = require_permission("access", level, step_up=step_up)

    async def check(staff: Annotated[Staff, Depends(permission)], access: Access) -> Staff:
        if access is None or access.role is not StaffRole.OWNER:
            raise AccessOwnerOnly
        return staff

    return Depends(check)


router = APIRouter(prefix="/access")

Look = Annotated[Staff, owner()]
Act = Annotated[Staff, owner("approve", step_up=True)]


@router.get("", response_model=AccessOut, summary="Access and security: the whole screen")
async def overview(staff: Look, service: AccessControl) -> AccessOut:
    return await service.overview(staff)


@router.post(
    "/reveal-path", response_model=LinkOut, summary="Show the whole private link (audited)"
)
async def reveal_path(staff: Annotated[Staff, owner("approve")], service: AccessControl) -> LinkOut:
    return LinkOut(link=await service.reveal(staff))


@router.post(
    "/change-path",
    response_model=LinkOut,
    summary="A new private link; the old one stops working at once",
)
async def change_path(
    body: ChangePathIn,
    request: Request,
    response: Response,
    staff: Act,
    now: StaffNow,
    service: AccessControl,
) -> LinkOut:
    row, link = await service.change_path(staff, now.session.id, body.reason, body.confirm)
    # the owner's own browser gets its cookies at the new address, and stays signed in
    paths = (f"/{row.admin_path}", staff_cookie_paths(request)[1])
    token = request.cookies.get(STAFF_COOKIE)
    if token:
        set_staff_cookie(response, token, paths)
    csrf = request.cookies.get(STAFF_CSRF_COOKIE)
    if csrf:
        set_staff_csrf_cookie(response, csrf, paths)
    return LinkOut(link=link)


@router.put("/allow-list", response_model=AllowListOut, summary="Turn the allow-list on or off")
async def allow_list_switch(
    body: AllowListSwitchIn, staff: Act, service: AccessControl
) -> AllowListOut:
    return await service.switch(staff, body.enabled, body.reason)


@router.post(
    "/allow-list/entries",
    response_model=AllowListOut,
    status_code=201,
    summary="Add an address or range",
)
async def allow_list_add(body: AllowListAddIn, staff: Act, service: AccessControl) -> AllowListOut:
    return await service.add_entry(staff, body.address, body.label, body.reason)


@router.post(
    "/allow-list/entries/{entry_id}/remove",
    response_model=AllowListOut,
    summary="Remove an entry",
)
async def allow_list_remove(
    entry_id: uuid.UUID, body: AllowListRemoveIn, staff: Act, service: AccessControl
) -> AllowListOut:
    return await service.remove_entry(staff, entry_id, body.reason)


@router.put(
    "/session-limits", response_model=SessionSettings, summary="Idle and longest session time"
)
async def session_limits(
    body: SessionSettingsIn, staff: Act, service: StaffSignIn
) -> SessionSettings:
    return await service.change_session_settings(staff, body)
