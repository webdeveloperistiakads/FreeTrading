"""Shared dependencies: db session, current user, require_role().

Phase: 2

  get_current_user    the logged in person (from the freya_access cookie), or 401
  get_optional_user   the same, or None for guests (and for a broken or expired cookie)
  require_role(...)   the logged in person, who must have one of the roles, or 403
  may(key, level)     a member of staff with that permission (admin routes), or 403
"""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.routing import iter_route_contexts

from app.core.audit_context import RequestActor, request_actor
from app.core.database import DbSession, get_db
from app.core.errors import AppError
from app.core.permissions import Role
from app.core.rate_limit import client_ip
from app.core.security import ACCESS_COOKIE
from app.core.staff_permissions import KEYS, LEGACY_OF, Level
from app.modules.admin.dependencies import get_staff_service
from app.modules.admin.exceptions import PermissionDenied
from app.modules.admin.schemas import Staff, StaffAccess
from app.modules.admin.staff_service import StaffService
from app.modules.auth.dependencies import AuthSvc
from app.modules.auth.exceptions import Forbidden, NotLoggedIn
from app.modules.sellers.dependencies import SellerAccounts
from app.modules.sellers.schemas import SellerContext
from app.modules.users.schemas import CurrentUser

__all__ = [
    "AnyStaff",
    "CurrentUserDep",
    "DbSession",
    "OptionalUser",
    "SellerCtx",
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


async def get_staff_access(
    user: CurrentUserDep, staff: Annotated[StaffService, Depends(get_staff_service)]
) -> StaffAccess | None:
    """The caller's staff role and permissions. FastAPI keeps it for this request only."""
    return await staff.access_for(user.id, user.roles)


Access = Annotated[StaffAccess | None, Depends(get_staff_access)]
ANY_STAFF = "*"


def require_permission(key: str, level: str = "view") -> Callable[..., Awaitable[Staff]]:
    """Every admin route declares one of these. No session: 401. Without the permission: 403 with
    the permission's key and nothing else."""
    if key != ANY_STAFF and key not in KEYS:
        raise ValueError(f"unknown permission key: {key}")
    needed = Level.of(level)

    async def checker(request: Request, access: Access) -> Staff:
        allowed = (
            access is not None
            and access.status == "active"
            and (key == ANY_STAFF or access.allows(key, needed))
        )
        if access is None or not allowed:
            raise PermissionDenied("staff" if key == ANY_STAFF else key, level)
        return Staff(
            user_id=access.user_id,
            role=LEGACY_OF[access.role].value,
            staff_role=access.role.value,
            ip=client_ip(request),
        )

    checker.permission = (key, level)  # type: ignore[attr-defined]
    return checker


def may(key: str, level: str = "view") -> Any:
    """`staff: Annotated[Staff, may("orders", "edit")]`"""
    return Depends(require_permission(key, level))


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
