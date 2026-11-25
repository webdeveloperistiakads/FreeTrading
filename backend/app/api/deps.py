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
from app.core.security import ACCESS_COOKIE
from app.modules.auth.dependencies import AuthSvc
from app.modules.auth.exceptions import Forbidden, NotLoggedIn
from app.modules.users.schemas import CurrentUser

__all__ = [
    "AdminUser",
    "CurrentUserDep",
    "DbSession",
    "OptionalUser",
    "SellerMember",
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


# Sellers and their staff. Phase 5 adds the seller shop the person belongs to to this check.
require_seller_member = require_role(Role.SELLER_OWNER, Role.SELLER_STAFF)

AdminUser = Annotated[CurrentUser, Depends(require_role(Role.ADMIN))]
SellerMember = Annotated[CurrentUser, Depends(require_seller_member)]
