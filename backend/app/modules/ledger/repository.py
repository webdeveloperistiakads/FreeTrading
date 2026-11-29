"""All database queries for ledger.

Phase: 6

Every read of a shop's money has the shop id inside the query.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Row,
    any_,
    case,
    func,
    literal,
    select,
    text,
    tuple_,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ledger.models import LedgerEntry, Payout


class LedgerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def commit(self) -> None:
        """For jobs that work in many short transactions (the payout run)."""
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()

    async def lock_seller(self, seller_id: uuid.UUID) -> None:
        """One money change per shop at a time (held until the transaction ends)."""
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"ledger:{seller_id}"},
        )

    async def add_entry(self, **values: Any) -> bool:
        """Write one entry. False when an entry with the same ref is already there."""
        statement = (
            insert(LedgerEntry)
            .values(id=uuid.uuid4(), **values)
            .on_conflict_do_nothing(index_elements=["ref"])
            .returning(LedgerEntry.id)
        )
        return (await self.session.execute(statement)).first() is not None

    async def sums(self, seller_id: uuid.UUID, now: datetime) -> tuple[int, int]:
        """(everything, the part that is available now)."""
        query = select(
            func.coalesce(func.sum(LedgerEntry.amount_poisha), 0),
            func.coalesce(
                func.sum(
                    case((LedgerEntry.available_at <= now, LedgerEntry.amount_poisha), else_=0)
                ),
                0,
            ),
        ).where(LedgerEntry.seller_id == seller_id)
        total, available = (await self.session.execute(query)).one()
        return int(total), int(available)

    async def entries(
        self,
        seller_id: uuid.UUID,
        *,
        kind: str | None,
        since: datetime | None,
        until: datetime | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Row[Any]]:
        """Newest first, each with the balance after it (counted over all entries, not only the
        filtered ones)."""
        running = (
            func.sum(LedgerEntry.amount_poisha)
            .over(order_by=(LedgerEntry.created_at, LedgerEntry.id))
            .label("balance_after")
        )
        inner = (
            select(
                LedgerEntry.id,
                LedgerEntry.seller_order_id,
                LedgerEntry.type,
                LedgerEntry.amount_poisha,
                LedgerEntry.available_at,
                LedgerEntry.note,
                LedgerEntry.created_at,
                running,
            )
            .where(LedgerEntry.seller_id == seller_id)
            .subquery()
        )
        query = select(inner)
        if kind:
            query = query.where(inner.c.type == kind)
        if since:
            query = query.where(inner.c.created_at >= since)
        if until:
            query = query.where(inner.c.created_at < until)
        if after:
            query = query.where(tuple_(inner.c.created_at, inner.c.id) < tuple_(*after))
        query = query.order_by(inner.c.created_at.desc(), inner.c.id.desc()).limit(limit)
        return list((await self.session.execute(query)).all())

    async def sale_recorded(self, seller_order_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        if not seller_order_ids:
            return set()
        query = select(LedgerEntry.seller_order_id).where(
            LedgerEntry.type == "sale",
            # one array, not one argument per id: months of deliveries are more than the 32,767
            # arguments a statement may have
            LedgerEntry.seller_order_id
            == any_(literal(seller_order_ids, ARRAY(UUID(as_uuid=True)))),
        )
        return {i for i in (await self.session.execute(query)).scalars() if i is not None}

    async def commission_returned(self, seller_order_id: uuid.UUID) -> int:
        """Commission already given back on this parcel (the positive commission entries)."""
        query = select(func.coalesce(func.sum(LedgerEntry.amount_poisha), 0)).where(
            LedgerEntry.seller_order_id == seller_order_id,
            LedgerEntry.type == "commission",
            LedgerEntry.amount_poisha > 0,
        )
        return int((await self.session.execute(query)).scalar_one())

    async def sellers_with_entries(self) -> list[uuid.UUID]:
        query = select(LedgerEntry.seller_id).distinct().order_by(LedgerEntry.seller_id)
        return list((await self.session.execute(query)).scalars())

    async def commission_between(self, since: datetime, until: datetime) -> int:
        """What Freya earned in commission (a positive number)."""
        query = select(func.coalesce(func.sum(LedgerEntry.amount_poisha), 0)).where(
            LedgerEntry.type == "commission",
            LedgerEntry.created_at >= since,
            LedgerEntry.created_at < until,
        )
        return -int((await self.session.execute(query)).scalar_one())

    async def export_entries(
        self, since: datetime, until: datetime, limit: int
    ) -> list[LedgerEntry]:
        query = (
            select(LedgerEntry)
            .where(LedgerEntry.created_at >= since, LedgerEntry.created_at < until)
            .order_by(LedgerEntry.created_at, LedgerEntry.id)
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())

    # ------------------------------------------------------------------ payouts
    async def add_payout(self, payout: Payout) -> None:
        self.session.add(payout)
        await self.session.flush()

    async def payout(self, payout_id: uuid.UUID, *, lock: bool = False) -> Payout | None:
        query = select(Payout).where(Payout.id == payout_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def has_payout_for_run(self, seller_id: uuid.UUID, run_date: Any) -> bool:
        query = select(Payout.id).where(
            Payout.seller_id == seller_id, Payout.run_date == run_date, Payout.status != "failed"
        )
        return (await self.session.execute(query)).first() is not None

    async def payouts(
        self,
        *,
        seller_id: uuid.UUID | None,
        status: str | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Payout]:
        query = select(Payout)
        if seller_id:
            query = query.where(Payout.seller_id == seller_id)
        if status:
            query = query.where(Payout.status == status)
        if after:
            query = query.where(tuple_(Payout.created_at, Payout.id) < tuple_(*after))
        query = query.order_by(Payout.created_at.desc(), Payout.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def flush(self) -> None:
        await self.session.flush()
