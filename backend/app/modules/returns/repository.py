"""All database queries for returns.

Phase: 6
"""

import uuid
from datetime import datetime

from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.returns.models import Refund


class ReturnsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, row: Refund) -> None:
        self.session.add(row)
        await self.session.flush()

    async def get(self, refund_id: uuid.UUID, *, lock: bool = False) -> Refund | None:
        query = select(Refund).where(Refund.id == refund_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def used_of_item(self, order_item_id: uuid.UUID) -> tuple[int, int]:
        """(units, poisha) already refunded or waiting to be, for one order item."""
        query = select(
            func.coalesce(func.sum(Refund.qty), 0),
            func.coalesce(func.sum(Refund.amount_poisha), 0),
        ).where(Refund.order_item_id == order_item_id, Refund.status != "cancelled")
        qty, amount = (await self.session.execute(query)).one()
        return int(qty), int(amount)

    async def page(
        self, status: str | None, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[Refund]:
        query = select(Refund)
        if status:
            query = query.where(Refund.status == status)
        if after:
            query = query.where(tuple_(Refund.created_at, Refund.id) < tuple_(*after))
        query = query.order_by(Refund.created_at.desc(), Refund.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def flush(self) -> None:
        await self.session.flush()

    async def refunded_parcels(self) -> set[uuid.UUID]:
        query = select(Refund.seller_order_id).where(Refund.status == "processed").distinct()
        return set((await self.session.execute(query)).scalars())
