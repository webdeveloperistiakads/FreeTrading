"""Queries about staff sign in, sessions, invites and the team list.

Phase: admin 2
"""

import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Any, cast

from sqlalchemy import CursorResult, Executable, and_, delete, func, or_, select, tuple_, update

from app.modules.admin.models import (
    AuditLog,
    StaffInvite,
    StaffMember,
    StaffOwnershipCode,
    StaffRecoveryCode,
    StaffSession,
    StaffSettings,
    StaffSignInAttempt,
)
from app.modules.admin.repository import AdminRepository


class StaffRepository(AdminRepository):
    async def _count(self, statement: Executable) -> int:
        return cast(CursorResult[Any], await self.session.execute(statement)).rowcount

    async def add(self, row: Any) -> Any:
        self.session.add(row)
        await self.session.flush()
        return row

    async def commit(self) -> None:
        """Keep what was written although the request is about to fail."""
        await self.session.commit()

    async def end_read(self) -> None:
        """Give the database connection back before slow work. Nothing may have been written."""
        await self.session.commit()

    # ------------------------------------------------------------------ members
    async def member(self, staff_id: uuid.UUID, *, lock: bool = False) -> StaffMember | None:
        query = select(StaffMember).where(StaffMember.id == staff_id)
        if lock:
            query = query.with_for_update()
        return (await self.session.execute(query)).scalar_one_or_none()

    async def count_failure(self, staff_id: uuid.UUID) -> int:
        """One more wrong try, counted by the database so that two at once are two."""
        statement = (
            update(StaffMember)
            .where(StaffMember.id == staff_id)
            .values(failed_attempts=StaffMember.failed_attempts + 1)
            .returning(StaffMember.failed_attempts)
        )
        return int((await self.session.execute(statement)).scalar_one())

    async def use_step(self, staff_id: uuid.UUID, step: int) -> bool:
        """Remember the time step of an accepted code. False if it was used already."""
        statement = (
            update(StaffMember)
            .where(
                StaffMember.id == staff_id,
                or_(StaffMember.totp_last_step.is_(None), StaffMember.totp_last_step < step),
            )
            .values(totp_last_step=step)
        )
        return await self._count(statement) == 1

    async def members(
        self,
        *,
        role: str | None = None,
        statuses: Collection[str],
        user_ids: Collection[uuid.UUID] | None = None,
        after: tuple[datetime, uuid.UUID] | None = None,
        limit: int | None = None,
    ) -> list[StaffMember]:
        query = select(StaffMember).where(StaffMember.status.in_(list(statuses)))
        if role:
            query = query.where(StaffMember.role == role)
        if user_ids is not None:
            query = query.where(StaffMember.user_id.in_(list(user_ids)))
        if after:
            query = query.where(tuple_(StaffMember.created_at, StaffMember.id) < tuple_(*after))
        query = query.order_by(StaffMember.created_at.desc(), StaffMember.id.desc())
        if limit:
            query = query.limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def deleted_before(self, cutoff: datetime) -> list[StaffMember]:
        query = select(StaffMember).where(
            StaffMember.status == "deleted",
            StaffMember.deleted_at < cutoff,
            StaffMember.released_at.is_(None),
        )
        return list((await self.session.execute(query)).scalars())

    # ------------------------------------------------------------------ sessions
    async def session_by_hash(self, token_hash: str) -> StaffSession | None:
        query = select(StaffSession).where(StaffSession.token_hash == token_hash)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def staff_session(self, session_id: uuid.UUID) -> StaffSession | None:
        return await self.session.get(StaffSession, session_id)

    async def open_sessions(
        self, now: datetime, user_id: uuid.UUID | None = None
    ) -> list[StaffSession]:
        """Signed in and neither ended, past its end nor idle too long; oldest first."""
        idle_since = func.make_interval(0, 0, 0, 0, 0, StaffSession.idle_minutes)
        query = select(StaffSession).where(
            StaffSession.kind == "full",
            StaffSession.revoked_at.is_(None),
            StaffSession.expires_at > now,
            StaffSession.last_seen_at + idle_since > now,
        )
        if user_id is not None:
            query = query.where(StaffSession.user_id == user_id)
        query = query.order_by(StaffSession.created_at, StaffSession.last_seen_at, StaffSession.id)
        return list((await self.session.execute(query)).scalars())

    async def revoke_sessions(
        self,
        now: datetime,
        reason: str,
        *,
        user_id: uuid.UUID | None = None,
        session_id: uuid.UUID | None = None,
        kinds: Collection[str] = ("full", "password", "enrol"),
        everyone: bool = False,
    ) -> int:
        assert user_id or session_id or everyone  # noqa: S101  (never all of them by accident)
        statement = update(StaffSession).where(
            StaffSession.revoked_at.is_(None), StaffSession.kind.in_(list(kinds))
        )
        if user_id:
            statement = statement.where(StaffSession.user_id == user_id)
        if session_id:
            statement = statement.where(StaffSession.id == session_id)
        return await self._count(statement.values(revoked_at=now, revoke_reason=reason))

    async def delete_old(self, sessions_before: datetime, attempts_before: datetime) -> int:
        gone = await self._count(
            delete(StaffSession).where(
                or_(
                    StaffSession.revoked_at < sessions_before,
                    StaffSession.expires_at < sessions_before,
                )
            )
        )
        return gone + await self._count(
            delete(StaffSignInAttempt).where(StaffSignInAttempt.created_at < attempts_before)
        )

    async def settings_row(self) -> StaffSettings | None:
        return (await self.session.execute(select(StaffSettings))).scalar_one_or_none()

    # ------------------------------------------------------------------ invites and codes
    async def invite_by_hash(self, token_hash: str) -> StaffInvite | None:
        query = select(StaffInvite).where(StaffInvite.token_hash == token_hash)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def claim_invite(self, invite_id: uuid.UUID, now: datetime) -> bool:
        """Use an invite up. False if somebody else just did."""
        statement = (
            update(StaffInvite)
            .where(
                StaffInvite.id == invite_id,
                StaffInvite.used_at.is_(None),
                StaffInvite.revoked_at.is_(None),
            )
            .values(used_at=now)
        )
        return await self._count(statement) == 1

    async def revoke_invites(self, staff_id: uuid.UUID, now: datetime) -> None:
        await self.session.execute(
            update(StaffInvite)
            .where(
                StaffInvite.staff_id == staff_id,
                StaffInvite.used_at.is_(None),
                StaffInvite.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )

    async def replace_recovery_codes(self, staff_id: uuid.UUID, hashes: list[str]) -> None:
        await self.session.execute(
            delete(StaffRecoveryCode).where(StaffRecoveryCode.staff_id == staff_id)
        )
        self.session.add_all(StaffRecoveryCode(staff_id=staff_id, code_hash=h) for h in hashes)
        await self.session.flush()

    async def use_recovery_code(self, staff_id: uuid.UUID, code_hash: str, now: datetime) -> bool:
        statement = (
            update(StaffRecoveryCode)
            .where(
                StaffRecoveryCode.staff_id == staff_id,
                StaffRecoveryCode.code_hash == code_hash,
                StaffRecoveryCode.used_at.is_(None),
            )
            .values(used_at=now)
        )
        return await self._count(statement) == 1

    async def ownership_code(self, staff_id: uuid.UUID) -> StaffOwnershipCode | None:
        query = (
            select(StaffOwnershipCode)
            .where(StaffOwnershipCode.staff_id == staff_id, StaffOwnershipCode.used_at.is_(None))
            .order_by(StaffOwnershipCode.created_at.desc())
            .limit(1)
            .with_for_update()
        )
        return (await self.session.execute(query)).scalar_one_or_none()

    async def drop_ownership_codes(self, staff_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(StaffOwnershipCode).where(StaffOwnershipCode.staff_id == staff_id)
        )

    # ------------------------------------------------------------------ activity
    async def activity(self, user_id: uuid.UUID, limit: int) -> list[AuditLog]:
        """What this person did, and what was done to their account."""
        query = (
            select(AuditLog)
            .where(
                or_(
                    AuditLog.actor_user_id == user_id,
                    and_(AuditLog.entity_type == "user", AuditLog.entity_id == str(user_id)),
                )
            )
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())
