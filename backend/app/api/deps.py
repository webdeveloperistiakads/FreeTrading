"""Shared dependencies: db session, current user, require_role().

Phase: 2

  get_current_user    the logged in person (from the freya_access cookie), or 401
  get_optional_user   the same, or None for guests (and for a broken or expired cookie)
  require_role(...)   the logged in person, who must have one of the roles, or 403
"""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request

from app.core.database import DbSession, get_db
from app.core.errors import AppError
from app.core.permissions import Role
from app.core.rate_limit import client_ip
from app.core.security import ACCESS_COOKIE
from app.modules.admin.schemas import Staff
from app.modules.auth.dependencies import AuthSvc
from app.modules.auth.exceptions import Forbidden, NotLoggedIn
from app.modules.sellers.dependencies import SellerAccounts
from app.modules.sellers.schemas import SellerContext
from app.modules.users.schemas import CurrentUser

__all__ = [
    "AdminStaff",
    "AdminUser",
    "ReadingStaff",
    "CurrentUserDep",
    "DbSession",
    "OptionalUser",
    "PharmacyStaff",
    "SupportStaff",
    "SellerCtx",
    "get_current_user",
    "get_db",
    "get_optional_user",
    "require_role",
    "require_seller_member",
]


async def get_current_user(request: Request, auth: AuthSvc) -> CurrentUser:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise NotLoggedIn
    user = await auth.authenticate_access(token)
    request.state.user_id = str(user.id)  # shows up in the request log line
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


AdminUser = Annotated[CurrentUser, Depends(require_role(Role.ADMIN))]


async def require_seller_member(user: CurrentUserDep, accounts: SellerAccounts) -> SellerContext:
    """The caller and the shop they work in (owner or staff), or 403 not_a_seller. The shop is
    always taken from the membership, never from the URL."""
    return await accounts.context(user)


SellerCtx = Annotated[SellerContext, Depends(require_seller_member)]


async def admin_staff(request: Request, user: AdminUser) -> Staff:
    """An admin about to do something: who, and from where (for the audit log)."""
    return Staff(user_id=user.id, role="admin", ip=client_ip(request))


async def reading_staff(
    request: Request,
    user: Annotated[CurrentUser, Depends(require_role(Role.ADMIN, Role.SUPPORT))],
) -> Staff:
    """Admin or support, for pages support may read."""
    role = "admin" if user.has_role(Role.ADMIN) else "support"
    return Staff(user_id=user.id, role=role, ip=client_ip(request))


AdminStaff = Annotated[Staff, Depends(admin_staff)]
ReadingStaff = Annotated[Staff, Depends(reading_staff)]


async def pharmacy_staff(
    request: Request,
    user: Annotated[CurrentUser, Depends(require_role(Role.PHARMACIST, Role.ADMIN))],
) -> Staff:
    role = "pharmacist" if user.has_role(Role.PHARMACIST) else "admin"
    return Staff(user_id=user.id, role=role, ip=client_ip(request))


async def support_staff(
    request: Request,
    user: Annotated[CurrentUser, Depends(require_role(Role.SUPPORT, Role.ADMIN))],
) -> Staff:
    role = "admin" if user.has_role(Role.ADMIN) else "support"
    return Staff(user_id=user.id, role=role, ip=client_ip(request))


PharmacyStaff = Annotated[Staff, Depends(pharmacy_staff)]
SupportStaff = Annotated[Staff, Depends(support_staff)]
