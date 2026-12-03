"""All database queries for auth.

Phase: 2
"""

import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import UserSession


class AuthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def end_read(self) -> None:
        """End a transaction that only read, which gives its connection back to the pool. Rows
        already loaded stay usable, and the next query starts a new transaction."""
        await self.session.commit()

    async def commit(self) -> None:
        await self.session.commit()

    async def add_session(self, row: UserSession) -> UserSession:
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_session(self, session_id: uuid.UUID) -> UserSession | None:
        return (
            await self.session.execute(select(UserSession).where(UserSession.id == session_id))
        ).scalar_one_or_none()

    async def get_session_by_hash(self, token_hash: str) -> UserSession | None:
        return (
            await self.session.execute(
                select(UserSession).where(UserSession.refresh_token_hash == token_hash)
            )
        ).scalar_one_or_none()

    async def list_active(self, user_id: uuid.UUID, now: datetime) -> list[UserSession]:
        result = await self.session.execute(
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
            .order_by(UserSession.last_used_at.desc())
        )
        return list(result.scalars())

    async def revoke(self, row: UserSession, reason: str, now: datetime) -> None:
        if row.revoked_at is None:
            row.revoked_at = now
            row.revoke_reason = reason
            await self.session.flush()

    async def revoke_all(
        self,
        user_id: uuid.UUID,
        reason: str,
        now: datetime,
        *,
        except_id: uuid.UUID | None = None,
    ) -> int:
        query = update(UserSession).where(
            UserSession.user_id == user_id, UserSession.revoked_at.is_(None)
        )
        if except_id is not None:
            query = query.where(UserSession.id != except_id)
        result = await self.session.execute(
            query.values(revoked_at=now, revoke_reason=reason).returning(UserSession.id)
        )
        return len(result.all())

    async def delete_stale(self, expired_before: datetime, revoked_before: datetime) -> int:
        """Remove sessions that ended long ago (expired, or revoked a while back)."""
        result = await self.session.execute(
            delete(UserSession)
            .where(
                (UserSession.expires_at < expired_before)
                | (UserSession.revoked_at < revoked_before)
            )
            .returning(UserSession.id)
        )
        return len(result.all())
