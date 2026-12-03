"""Admin: accounts. Support may search and read; only an admin changes anything.

Phase: 6
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import may
from app.core.pagination import CursorPage
from app.core.permissions import Role
from app.modules.admin.schemas import Staff
from app.modules.users.admin_service import UsersAdminService
from app.modules.users.dependencies import get_users_admin
from app.modules.users.schemas import AdminUserDetail, AdminUserRow, RolesIn

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Service = Annotated[UsersAdminService, Depends(get_users_admin)]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/users", response_model=CursorPage[AdminUserRow], summary="Search accounts")
async def users(
    staff: Annotated[Staff, may("customers")],
    service: Service,
    q: Annotated[str | None, Query(max_length=80)] = None,
    role: Role | None = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[AdminUserRow]:
    return await service.search(q, role, cursor, limit)


@router.get("/users/{user_id}", response_model=AdminUserDetail, summary="One account")
async def user(
    user_id: uuid.UUID, staff: Annotated[Staff, may("customers")], service: Service
) -> AdminUserDetail:
    return await service.detail(user_id)


@router.post("/users/{user_id}/block", response_model=AdminUserDetail, summary="Block and sign out")
async def block(
    user_id: uuid.UUID, staff: Annotated[Staff, may("customers", "approve")], service: Service
) -> AdminUserDetail:
    return await service.set_blocked(user_id, True, staff)


@router.post("/users/{user_id}/unblock", response_model=AdminUserDetail, summary="Unblock")
async def unblock(
    user_id: uuid.UUID, staff: Annotated[Staff, may("customers", "approve")], service: Service
) -> AdminUserDetail:
    return await service.set_blocked(user_id, False, staff)


@router.post(
    "/users/{user_id}/reset-sessions", response_model=AdminUserDetail, summary="Sign out everywhere"
)
async def reset_sessions(
    user_id: uuid.UUID, staff: Annotated[Staff, may("customers", "approve")], service: Service
) -> AdminUserDetail:
    return await service.reset_sessions(user_id, staff)


@router.put("/users/{user_id}/roles", response_model=AdminUserDetail, summary="Change roles")
async def roles(
    user_id: uuid.UUID,
    body: RolesIn,
    staff: Annotated[Staff, may("team", "approve", step_up=True)],
    service: Service,
) -> AdminUserDetail:
    return await service.set_roles(user_id, body, staff)
