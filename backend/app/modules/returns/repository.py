"""All database queries for returns.

Phase: 6
"""

import uuid
from datetime import datetime

from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.returns.models import Refund, ReturnItem, ReturnRequest, return_number_seq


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

    # ------------------------------------------------------------------ return requests
    async def shop_counts(self, seller_id: uuid.UUID, since: datetime) -> tuple[int, int]:
        """(requests waiting for the shop's decision, requests since then that were not rejected)."""
        waiting = await self.session.scalar(
            select(func.count()).where(
                ReturnRequest.seller_id == seller_id, ReturnRequest.status == "requested"
            )
        )
        recent = await self.session.scalar(
            select(func.count()).where(
                ReturnRequest.seller_id == seller_id,
                ReturnRequest.status != "rejected",
                ReturnRequest.created_at >= since,
            )
        )
        return int(waiting or 0), int(recent or 0)

    async def next_number(self) -> int:
        return int(await self.session.scalar(select(return_number_seq.next_value())) or 0)

    async def add_all(self, rows: list[ReturnRequest] | list[ReturnItem]) -> None:
        self.session.add_all(rows)
        await self.session.flush()

    async def request(self, number: str, *, lock: bool = False) -> ReturnRequest | None:
        query = select(ReturnRequest).where(ReturnRequest.number == number)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def request_by_id(
        self, request_id: uuid.UUID, *, lock: bool = False
    ) -> ReturnRequest | None:
        query = select(ReturnRequest).where(ReturnRequest.id == request_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def requests(
        self,
        *,
        user_id: uuid.UUID | None = None,
        seller_id: uuid.UUID | None = None,
        status: str | None = None,
        older_than: datetime | None = None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[ReturnRequest]:
        query = select(ReturnRequest)
        if user_id:
            query = query.where(ReturnRequest.user_id == user_id)
        if seller_id:
            query = query.where(ReturnRequest.seller_id == seller_id)
        if status:
            query = query.where(ReturnRequest.status == status)
        if older_than:
            query = query.where(ReturnRequest.created_at < older_than)
        if after:
            query = query.where(tuple_(ReturnRequest.created_at, ReturnRequest.id) < tuple_(*after))
        query = query.order_by(ReturnRequest.created_at.desc(), ReturnRequest.id.desc())
        return list((await self.session.execute(query.limit(limit))).scalars())

    async def items_of(self, request_ids: list[uuid.UUID]) -> list[ReturnItem]:
        if not request_ids:
            return []
        query = (
            select(ReturnItem)
            .where(ReturnItem.return_request_id.in_(request_ids))
            .order_by(ReturnItem.created_at, ReturnItem.id)
        )
        return list((await self.session.execute(query)).scalars())

    async def units_taken(self, order_item_id: uuid.UUID) -> int:
        """Units already in a return (not rejected), plus units refunded without a return."""
        in_returns = (
            select(func.coalesce(func.sum(ReturnItem.qty), 0))
            .join(ReturnRequest, ReturnRequest.id == ReturnItem.return_request_id)
            .where(ReturnItem.order_item_id == order_item_id, ReturnRequest.status != "rejected")
        )
        by_hand = select(func.coalesce(func.sum(Refund.qty), 0)).where(
            Refund.order_item_id == order_item_id,
            Refund.status != "cancelled",
            Refund.return_request_id.is_(None),
        )
        return int((await self.session.execute(in_returns)).scalar_one()) + int(
            (await self.session.execute(by_hand)).scalar_one()
        )

    async def refunds_of(self, request_ids: list[uuid.UUID]) -> list[Refund]:
        if not request_ids:
            return []
        query = select(Refund).where(Refund.return_request_id.in_(request_ids))
        return list((await self.session.execute(query)).scalars())
