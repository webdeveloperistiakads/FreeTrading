"""Who is staff, in which role and with which permissions; the owner and the overrides.

Phase: admin 1

The old role column (user_roles) still says whether an account is staff at all. staff_members adds
the new role, the state and the person's own extras and removals. An account with an old role and
no row (made before, or by an old tool) gets the mapped role: an admin counts as a co-admin.
"""

import uuid
from collections.abc import Collection
from datetime import UTC, datetime

from app.core import clock
from app.core.audit_context import area_of, device_of
from app.core.permissions import Role
from app.core.staff_permissions import (
    FROM_LEGACY,
    KEYS,
    LEGACY_OF,
    NONE,
    STAFF_LEGACY,
    Level,
    StaffRole,
    effective_permissions,
    never_allowed,
)
from app.modules.admin.exceptions import (
    NotForThisRole,
    NotStaff,
    OwnerExists,
    OwnerOnly,
    OwnerProtected,
    UnknownPermission,
    WrongStatus,
)
from app.modules.admin.models import StaffMember
from app.modules.admin.schemas import Staff, StaffAccess
from app.modules.admin.service import AdminService
from app.modules.admin.staff_repository import StaffRepository

NO_ROLE = "no staff role left"


def staff_roles_of(roles: Collection[str]) -> list[StaffRole]:
    """The staff roles the old role column stands for, the strongest first."""
    return [FROM_LEGACY[role] for role in STAFF_LEGACY if role.value in roles]


class StaffService:
    def __init__(self, repo: StaffRepository, audit: AdminService) -> None:
        self.repo = repo
        self.audit = audit

    async def access_for(self, user_id: uuid.UUID, roles: Collection[str]) -> StaffAccess | None:
        """None for somebody who is no member of staff at all."""
        derived = staff_roles_of(roles)
        if not derived:
            return None
        row = await self.repo.staff_member(user_id)
        overrides: dict[str, str] = {}
        role, also = derived[0], derived[1:]
        if row is not None and LEGACY_OF[StaffRole(row.role)].value in roles:
            role = StaffRole(row.role)
            also = [r for r in derived if LEGACY_OF[r] != LEGACY_OF[role]]
            overrides = await self.repo.overrides(row.id)
        status = row.status if row is not None else "active"
        permissions = effective_permissions(role, overrides, also) if status == "active" else {}
        return StaffAccess(
            user_id=user_id,
            staff_id=row.id if row is not None else None,
            role=role,
            status=status,
            permissions=permissions,
            must_set_up_2fa=row.must_set_up_2fa if row is not None else True,
        )

    async def is_owner(self, user_id: uuid.UUID) -> bool:
        row = await self.repo.staff_member(user_id)
        return row is not None and row.role == StaffRole.OWNER and row.status == "active"

    async def protect_owner(self, user_id: uuid.UUID) -> None:
        """The owner's account is never blocked, signed out or given other roles by this path."""
        if await self.is_owner(user_id):
            raise OwnerProtected

    async def guard_account_change(
        self, actor: Staff, target_id: uuid.UUID, target_roles: Collection[str]
    ) -> None:
        """Another member of staff may be changed by the owner alone."""
        await self.protect_owner(target_id)
        if staff_roles_of(target_roles) and not await self.is_owner(actor.user_id):
            raise OwnerOnly

    async def _row(self, user_id: uuid.UUID, role: StaffRole, by: uuid.UUID | None) -> StaffMember:
        row = await self.repo.staff_member(user_id)
        if row is None:
            row = await self.repo.add_staff_member(
                StaffMember(user_id=user_id, role=role.value, status="active", created_by=by)
            )
        return row

    async def member_row(self, user_id: uuid.UUID, role: StaffRole) -> StaffMember:
        """The staff row of an account that has a staff role, made if it is still missing."""
        return await self._row(user_id, role, None)

    async def end_sessions(self, user_id: uuid.UUID, reason: str) -> int:
        """End every staff session of one person at once."""
        return await self.repo.revoke_sessions(clock.utcnow(), reason, user_id=user_id)

    async def sync(
        self, user_id: uuid.UUID, roles: Collection[str], by: uuid.UUID | None = None
    ) -> None:
        """Keep the staff row in step after the old role column changed."""
        derived = staff_roles_of(roles)
        row = await self.repo.staff_member(user_id)
        if row is None:
            if derived:
                await self._row(user_id, derived[0], by)
            return
        await self.protect_owner(user_id)
        await self.end_sessions(user_id, "role_changed")
        if row.status == "deleted":
            return
        if not derived:
            if row.status != "disabled":
                row.status = "disabled"
                row.disabled_at = datetime.now(UTC)
                row.disabled_by = by
                row.disabled_reason = NO_ROLE
                await self.repo.clear_overrides(row.id)
        else:
            if LEGACY_OF[StaffRole(row.role)].value not in roles:
                row.role = derived[0].value
                await self.repo.clear_overrides(row.id)  # extras belong to the old role
            # a role given back undoes only what taking the roles away did: an invite stays an
            # invite, and somebody disabled on purpose stays disabled
            if row.status == "disabled" and row.disabled_reason == NO_ROLE:
                row.status = "active"
                row.disabled_at = row.disabled_by = row.disabled_reason = None
        await self.repo.flush()

    async def has_owner(self) -> bool:
        return await self.repo.active_owner() is not None

    async def register(self, user_id: uuid.UUID, roles: Collection[str]) -> bool:
        """After a server script gave somebody a staff role: keep the staff row in step. The first
        admin made while there is no owner becomes the owner. True if this account is the owner."""
        if await self.is_owner(user_id):
            return True
        existing = await self.repo.staff_member(user_id)
        if existing is not None and existing.status == "deleted":
            raise WrongStatus("That staff account was deleted. Use another phone number.")
        if existing is not None and existing.status == "disabled":
            existing.status = "active"  # the server's own scripts switch an account back on
            existing.disabled_at = existing.disabled_by = existing.disabled_reason = None
        if Role.ADMIN.value in roles and not await self.has_owner():
            await self.make_owner(user_id)
            return True
        await self.sync(user_id, roles)
        return False

    async def make_owner(self, user_id: uuid.UUID) -> None:
        """Name the owner. Refused while somebody else is the owner. The caller gives the account
        the old admin role first."""
        owner = await self.repo.active_owner()
        if owner is not None:
            if owner.user_id == user_id:
                return
            raise OwnerExists
        row = await self._row(user_id, StaffRole.OWNER, None)
        before = row.role
        row.role, row.status = StaffRole.OWNER.value, "active"
        row.disabled_at = row.disabled_by = row.disabled_reason = None
        await self.repo.clear_overrides(row.id)
        await self.repo.flush()
        await self.audit.record_audit(
            action="staff.make_owner",
            entity_type="user",
            entity_id=str(user_id),
            actor_role="script",
            before={"role": before},
            after={"role": row.role},
        )

    async def set_override(
        self, actor: Staff, user_id: uuid.UUID, key: str, level: str | None
    ) -> None:
        """Give or take one permission of one person (level "none" takes it away, None goes back
        to the role's default). The owner alone may do this."""
        if not await self.is_owner(actor.user_id):
            raise OwnerOnly
        await self.protect_owner(user_id)
        row = await self.repo.staff_member(user_id)
        if row is None:
            raise NotStaff
        if key not in KEYS or (level not in (None, NONE) and level not in _LEVELS):
            raise UnknownPermission
        if level not in (None, NONE) and never_allowed(StaffRole(row.role), key):
            raise NotForThisRole(key)
        before = (await self.repo.overrides(row.id)).get(key)
        await self.repo.set_override(row.id, key, level, actor.user_id)
        await self.audit.record_audit(
            action="staff.permission",
            entity_type="user",
            entity_id=str(user_id),
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            before={"permission": key, "level": before},
            after={"permission": key, "level": level},
            ip=actor.ip,
        )

    # ------------------------------------------------------------------ sign in and out
    async def signed_in(
        self,
        user_id: uuid.UUID,
        name: str,
        roles: Collection[str],
        *,
        ip: str | None,
        user_agent: str | None,
    ) -> None:
        derived = staff_roles_of(roles)
        if not derived:
            return
        row = await self._row(user_id, derived[0], None)
        row.last_sign_in_at = datetime.now(UTC)
        row.last_sign_in_device = device_of(user_agent)
        row.last_sign_in_area = area_of(ip) if ip else None
        await self.repo.flush()
        await self.sign_event("staff.sign_in", user_id, name, roles, ip=ip, user_agent=user_agent)

    async def sign_event(
        self,
        action: str,
        user_id: uuid.UUID,
        name: str,
        roles: Collection[str],
        *,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> bool:
        """Writes a sign in event of a member of staff; False for everybody else."""
        derived = staff_roles_of(roles)
        if not derived:
            return False
        await self.audit.record_audit(
            action=action,
            entity_type="user",
            entity_id=str(user_id),
            actor_user_id=user_id,
            actor_name=name,
            actor_role=LEGACY_OF[derived[0]].value,
            ip=ip,
            user_agent=user_agent,
        )
        return True


_LEVELS = frozenset(level.word for level in Level)
