"""Shared dependencies: db session, current user, require_role().

Phase: 2
"""

from collections.abc import Callable
from typing import Annotated, Any, Never

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import Role

DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]


async def get_current_user() -> Never:
    raise NotImplementedError("Phase 2")


async def get_optional_user() -> Never:
    raise NotImplementedError("Phase 2")


def require_role(*roles: Role) -> Callable[..., Any]:
    raise NotImplementedError("Phase 2")
