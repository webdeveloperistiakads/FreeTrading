"""All database queries for pharmacy.

Phase: 7
"""

import uuid
from datetime import date, datetime

from sqlalchemy import func, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.pharmacy.models import Prescription, PrescriptionReview


class PharmacyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, row: Prescription | PrescriptionReview) -> None:
        self.session.add(row)
        await self.session.flush()

    async def get(self, prescription_id: uuid.UUID, *, lock: bool = False) -> Prescription | None:
        query = select(Prescription).where(Prescription.id == prescription_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def waiting_count(self, user_id: uuid.UUID) -> int:
        query = select(func.count()).where(
            Prescription.user_id == user_id, Prescription.status == "pending"
        )
        return int((await self.session.execute(query)).scalar_one())

    async def of_user(
        self, user_id: uuid.UUID, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[Prescription]:
        """Newest first."""
        query = select(Prescription).where(Prescription.user_id == user_id)
        if after:
            query = query.where(tuple_(Prescription.created_at, Prescription.id) < tuple_(*after))
        query = query.order_by(Prescription.created_at.desc(), Prescription.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def queue(
        self, status: str, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[Prescription]:
        """Oldest first: the longest waiting is checked first."""
        query = select(Prescription).where(Prescription.status == status)
        if after:
            query = query.where(tuple_(Prescription.created_at, Prescription.id) > tuple_(*after))
        query = query.order_by(Prescription.created_at, Prescription.id).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def valid(self, user_id: uuid.UUID, today: date) -> list[Prescription]:
        """Approved and not over, the one lasting longest first."""
        query = (
            select(Prescription)
            .where(
                Prescription.user_id == user_id,
                Prescription.status == "approved",
                Prescription.expires_on >= today,
            )
            .order_by(Prescription.expires_on.desc(), Prescription.id)
        )
        return list((await self.session.execute(query)).scalars())

    async def ran_out(self, today: date, limit: int = 500) -> list[Prescription]:
        query = (
            select(Prescription)
            .where(Prescription.status == "approved", Prescription.expires_on < today)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list((await self.session.execute(query)).scalars())

    async def old_files(
        self, expired_before: date, rejected_before: datetime, limit: int = 500
    ) -> list[Prescription]:
        query = (
            select(Prescription)
            .where(
                Prescription.files_deleted_at.is_(None),
                or_(
                    Prescription.expires_on < expired_before,
                    (Prescription.status == "rejected")
                    & (Prescription.reviewed_at < rejected_before),
                ),
            )
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return list((await self.session.execute(query)).scalars())

    async def flush(self) -> None:
        await self.session.flush()
