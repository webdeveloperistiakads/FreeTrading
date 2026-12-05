"""Queries about the private admin address and the office allow-list.

Phase: admin 3
"""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.modules.admin.models import AdminAccess, AdminAllowlistEntry, AuditLog, StaffSignInAttempt
from app.modules.admin.staff_repository import StaffRepository


class AccessRepository(StaffRepository):
    async def access_row(self, *, lock: bool = False) -> AdminAccess | None:
        query = select(AdminAccess)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def create_access_row(self, admin_path: str, api_prefix: str) -> None:
        """Does nothing when another process made the row first."""
        await self.session.execute(
            insert(AdminAccess)
            .values(id=uuid.uuid4(), admin_path=admin_path, api_prefix=api_prefix)
            .on_conflict_do_nothing()
        )

    async def allowlist(self) -> list[AdminAllowlistEntry]:
        query = (
            select(AdminAllowlistEntry)
            .where(AdminAllowlistEntry.deleted_at.is_(None))
            .order_by(AdminAllowlistEntry.created_at, AdminAllowlistEntry.id)
        )
        return list((await self.session.execute(query)).scalars())

    async def count_actions(self, action: str, since: datetime) -> int:
        query = select(func.count()).where(AuditLog.action == action, AuditLog.created_at > since)
        return int((await self.session.execute(query)).scalar_one())

    async def recent_attempts(self, limit: int) -> list[StaffSignInAttempt]:
        query = (
            select(StaffSignInAttempt)
            .order_by(StaffSignInAttempt.created_at.desc(), StaffSignInAttempt.id.desc())
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())
