"""What staff see and an admin does with accounts.

Phase: 6

Support may look. Only an admin blocks, unblocks, signs people out or changes roles, and never
for their own account (so an admin cannot lock themselves out by mistake).
"""

import uuid
from datetime import datetime
from typing import Any

from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.permissions import Role
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.admin.staff_service import StaffService
from app.modules.auth.service import AuthService
from app.modules.users.exceptions import OwnAccount, UserNotFound
from app.modules.users.models import User
from app.modules.users.repository import UsersRepository
from app.modules.users.schemas import AdminUserDetail, AdminUserRow, RolesIn

ASSIGNABLE = (
    Role.CUSTOMER,
    Role.SUPPORT,
    Role.ADMIN,
    Role.PHARMACIST,
    Role.OPERATIONS,
    Role.FINANCE,
)


class UsersAdminService:
    def __init__(
        self, repo: UsersRepository, auth: AuthService, admin: AdminService, staff: StaffService
    ) -> None:
        self.staff = staff
        self.repo = repo
        self.auth = auth
        self.admin = admin

    @staticmethod
    def _row(user: User) -> AdminUserRow:
        return AdminUserRow(
            id=user.id,
            name=user.name,
            phone=user.phone,
            email=user.email,
            roles=user.role_names,
            status=user.status,
            created_at=user.created_at,
            last_login_at=user.last_login_at,
        )

    async def search(
        self, query: str | None, role: str | None, cursor: str | None, limit: int
    ) -> CursorPage[AdminUserRow]:
        text = (query or "").strip() or None
        phone = None
        if text:
            digits = "".join(c for c in text if c not in " -()+")
            if digits.isdigit() and len(digits) >= 5:
                phone, text = digits[-10:], None
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.search(text, phone, role, after, limit + 1)
        page = rows[:limit]
        more = len(rows) > limit
        return CursorPage(
            items=[self._row(u) for u in page],
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    async def _user(self, user_id: uuid.UUID) -> User:
        user = await self.repo.get_by_id(user_id)
        if user is None:
            raise UserNotFound
        return user

    async def detail(self, user_id: uuid.UUID) -> AdminUserDetail:
        user = await self._user(user_id)
        sessions = await self.auth.list_sessions(user.id, uuid.UUID(int=0))
        return AdminUserDetail(
            **self._row(user).model_dump(),
            phone_verified=user.phone_verified_at is not None,
            active_sessions=len(sessions),
        )

    async def set_blocked(self, user_id: uuid.UUID, blocked: bool, staff: Staff) -> AdminUserDetail:
        if user_id == staff.user_id:
            raise OwnAccount
        user = await self._user(user_id)
        await self.staff.guard_account_change(staff, user.id, user.role_names)
        before = user.status
        user.status = "blocked" if blocked else "active"
        await self.repo.flush()
        if blocked:  # signed out everywhere at once
            await self.auth.logout_all(user.id)
            await self.staff.end_sessions(user.id, "blocked")
        await self._audit(
            staff,
            "user.block" if blocked else "user.unblock",
            user.id,
            before={"status": before},
            after={"status": user.status},
        )
        return await self.detail(user.id)

    async def reset_sessions(self, user_id: uuid.UUID, staff: Staff) -> AdminUserDetail:
        if user_id == staff.user_id:
            raise OwnAccount
        user = await self._user(user_id)
        await self.staff.guard_account_change(staff, user.id, user.role_names)
        ended = await self.auth.logout_all(user.id)
        ended += await self.staff.end_sessions(user.id, "ended")
        await self._audit(staff, "user.reset_sessions", user.id, after={"sessions_ended": ended})
        return await self.detail(user.id)

    async def set_roles(self, user_id: uuid.UUID, data: RolesIn, staff: Staff) -> AdminUserDetail:
        if user_id == staff.user_id:
            raise OwnAccount
        user = await self._user(user_id)
        await self.staff.protect_owner(user.id)
        before = list(user.role_names)
        wanted = {Role(r) for r in data.roles}
        for role in ASSIGNABLE:
            if role in wanted:
                await self.repo.add_role(user.id, str(role))
            else:
                await self.repo.remove_role(user.id, str(role))
        after = await self.detail(user.id)
        await self.staff.sync(user.id, after.roles, staff.user_id)
        await self._audit(
            staff, "user.roles", user.id, before={"roles": before}, after={"roles": after.roles}
        )
        return after

    async def _audit(
        self,
        staff: Staff,
        action: str,
        user_id: uuid.UUID,
        *,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type="user",
            entity_id=str(user_id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before=before,
            after=after,
            ip=staff.ip,
        )
