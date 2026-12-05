"""Shared dependencies: db session, current user, require_role().

Phase: 2

  get_current_user    the logged in person (from the freya_access cookie), or 401
  get_optional_user   the same, or None for guests (and for a broken or expired cookie)
  require_role(...)   the logged in person, who must have one of the roles, or 403
  may(key, level)     a member of staff with that permission (admin routes), or 403

Staff are known by their own session (the freya_staff cookie, staff_auth_service.py) and by nothing
else, and only behind the admin gate (admin_gate.py): without such a session an admin address
answers like any unknown one.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.routing import iter_route_contexts

from app.core.audit_context import RequestActor, request_actor
from app.core.database import DbSession, get_db
from app.core.errors import AppError
from app.core.permissions import Role
from app.core.rate_limit import client_ip
from app.core.security import ACCESS_COOKIE, STAFF_COOKIE
from app.core.staff_permissions import KEYS, LEGACY_OF, Level
from app.modules.admin.dependencies import get_staff_service
from app.modules.admin.exceptions import PermissionDenied, SetupRequired
from app.modules.admin.schemas import Staff, StaffAccess
from app.modules.admin.staff_auth_service import StaffAuthService, StaffSessionRow
from app.modules.admin.staff_dependencies import StaffSignIn
from app.modules.admin.staff_service import StaffService
from app.modules.auth.dependencies import AuthSvc
from app.modules.auth.exceptions import Forbidden, NotLoggedIn
from app.modules.sellers.dependencies import SellerAccounts
from app.modules.sellers.schemas import SellerContext
from app.modules.users.schemas import CurrentUser

__all__ = [
    "AnySession",
    "AnyStaff",
    "CurrentUserDep",
    "DbSession",
    "HalfSignedIn",
    "OptionalUser",
    "SellerCtx",
    "StaffNow",
    "UploaderDep",
    "get_current_user",
    "get_db",
    "get_optional_user",
    "may",
    "require_permission",
    "require_role",
    "require_seller_member",
]


async def get_current_user(request: Request, auth: AuthSvc) -> CurrentUser:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise NotLoggedIn
    user = await auth.authenticate_access(token)
    request.state.user_id = str(user.id)  # shows up in the request log line
    request_actor.set(
        RequestActor(user.id, user.name, client_ip(request), request.headers.get("user-agent"))
    )
    return user


async def get_optional_user(request: Request, auth: AuthSvc) -> CurrentUser | None:
    """None for guests. A bad or expired cookie counts as a guest too."""
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        return None
    try:
        user = await auth.authenticate_access(token)
    except AppError:
        return None
    request.state.user_id = str(user.id)
    return user


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
OptionalUser = Annotated[CurrentUser | None, Depends(get_optional_user)]


def require_role(*roles: Role) -> Callable[..., Awaitable[CurrentUser]]:
    """Use as Depends(require_role(Role.ADMIN)). Several roles mean any one of them is enough."""

    async def checker(user: CurrentUserDep) -> CurrentUser:
        if not user.has_role(*roles):
            raise Forbidden
        return user

    return checker


async def require_seller_member(user: CurrentUserDep, accounts: SellerAccounts) -> SellerContext:
    """The caller and the shop they work in (owner or staff), or 403 not_a_seller. The shop is
    always taken from the membership, never from the URL."""
    return await accounts.context(user)


SellerCtx = Annotated[SellerContext, Depends(require_seller_member)]


@dataclass(frozen=True)
class StaffContext:
    session: StaffSessionRow
    user: CurrentUser


async def get_staff_session(request: Request, sign_in: StaffSignIn) -> StaffContext:
    """Whoever holds a live staff session, of any kind. Looked up on every request. Only for a
    request that came through the admin gate: anywhere else the staff cookie means nothing, so
    that no address reaches a staff route around the private address and the allow-list."""
    if getattr(request.state, "admin_cookie_paths", None) is None:
        raise NotLoggedIn
    row, user = await sign_in.resolve(request.cookies.get(STAFF_COOKIE))
    request.state.user_id = str(user.id)
    request_actor.set(
        RequestActor(user.id, user.name, client_ip(request), request.headers.get("user-agent"))
    )
    return StaffContext(row, user)


AnySession = Annotated[StaffContext, Depends(get_staff_session)]


async def get_half_signed_in(context: AnySession) -> StaffSessionRow:
    """For the steps between the password and a finished sign in."""
    return context.session


HalfSignedIn = Annotated[StaffSessionRow, Depends(get_half_signed_in)]


async def get_signed_in_staff(context: AnySession) -> StaffContext:
    """Signed in with both steps. Somebody who still has to set the authenticator app up is told
    so; somebody who has not typed the code yet is not signed in."""
    if context.session.kind == "enrol":
        raise SetupRequired
    if context.session.kind != "full":
        raise NotLoggedIn
    return context


StaffNow = Annotated[StaffContext, Depends(get_signed_in_staff)]


async def get_staff_access(
    context: StaffNow, staff: Annotated[StaffService, Depends(get_staff_service)]
) -> StaffAccess | None:
    """The caller's staff role and permissions. FastAPI keeps it for this request only."""
    return await staff.access_for(context.user.id, context.user.roles)


Access = Annotated[StaffAccess | None, Depends(get_staff_access)]
ANY_STAFF = "*"


def require_permission(
    key: str, level: str = "view", *, step_up: bool = False
) -> Callable[..., Awaitable[Staff]]:
    """Every admin route declares one of these. No session: 401. Without the permission: 403 with
    the permission's key and nothing else. `step_up`: a dangerous action, which also needs a
    two-factor code from the last 10 minutes (403 step_up_required)."""
    if key != ANY_STAFF and key not in KEYS:
        raise ValueError(f"unknown permission key: {key}")
    needed = Level.of(level)

    async def checker(request: Request, context: StaffNow, access: Access) -> Staff:
        allowed = (
            access is not None
            and access.status == "active"
            and (key == ANY_STAFF or access.allows(key, needed))
        )
        if access is None or not allowed:
            raise PermissionDenied("staff" if key == ANY_STAFF else key, level)
        if step_up:
            StaffAuthService.require_step_up(context.session)
        return Staff(
            user_id=access.user_id,
            role=LEGACY_OF[access.role].value,
            staff_role=access.role.value,
            ip=client_ip(request),
        )

    checker.permission = (key, level)  # type: ignore[attr-defined]
    checker.step_up = step_up  # type: ignore[attr-defined]
    return checker


def may(key: str, level: str = "view", *, step_up: bool = False) -> Any:
    """`staff: Annotated[Staff, may("orders", "edit")]`"""
    return Depends(require_permission(key, level, step_up=step_up))


@dataclass(frozen=True)
class Uploader:
    user: CurrentUser
    staff: StaffAccess | None


async def get_uploader(
    request: Request,
    auth: AuthSvc,
    sign_in: StaffSignIn,
    staff: Annotated[StaffService, Depends(get_staff_service)],
) -> Uploader:
    """Uploads are used by shops (customer login) and by staff (staff session)."""
    if request.cookies.get(STAFF_COOKIE):
        try:
            context = await get_signed_in_staff(await get_staff_session(request, sign_in))
        except AppError:
            if not request.cookies.get(ACCESS_COOKIE):
                raise
        else:
            access = await staff.access_for(context.user.id, context.user.roles)
            return Uploader(context.user, access)
    return Uploader(await get_current_user(request, auth), None)


UploaderDep = Annotated[Uploader, Depends(get_uploader)]


AnyStaff = Annotated[Staff, may(ANY_STAFF)]

ADMIN_PREFIXES = ("/api/v1/admin/", "/api/v1/pharmacy/")


def _declares(dependant: Any) -> bool:
    return any(
        hasattr(child.call, "permission") or _declares(child) for child in dependant.dependencies
    )


def undeclared_admin_routes(routes: Any) -> list[str]:
    """Admin routes that name no permission. The app refuses to start while there is one."""
    found = []
    for context in iter_route_contexts(routes):
        dependant = getattr(context, "dependant", None)
        path = context.path or ""
        if dependant is None or not path.startswith(ADMIN_PREFIXES):
            continue
        if not _declares(dependant):
            found += [f"{method} {path}" for method in sorted(context.methods or ())]
    return found
