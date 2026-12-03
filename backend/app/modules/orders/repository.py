"""All database queries for orders.

Phase: 4

Customer reads always filter by user_id inside the query.
"""

import uuid
from collections.abc import Sequence
from datetime import date, datetime, timedelta

from sqlalchemy import ColumnElement, func, or_, select, tuple_, union
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.orders.models import Order, OrderItem, OrderStatusEvent, SellerOrder

# The parcel is with the shop or on its way: not delivered, not cancelled, not failed.
OPEN_PARCEL_STATUSES = ("pending", "confirmed", "packed", "handed_to_courier", "out_for_delivery")
LIKE_ESCAPE = "\\"


def contains(words: str) -> str:
    """The words as a LIKE pattern that finds them anywhere: % and _ typed by a person mean themselves."""
    safe = words.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
    safe = safe.replace("%", LIKE_ESCAPE + "%").replace("_", LIKE_ESCAPE + "_")
    return f"%{safe}%"


def _paid_or_cash() -> ColumnElement[bool]:
    """Shops and sales figures never see an online order before its money arrived."""
    return or_(Order.payment_method == "cod", Order.payment_status != "unpaid")


class OrdersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def try_add_order(self, order: Order) -> bool:
        """Insert the order. False when its number is already taken (try another)."""
        try:
            async with self.session.begin_nested():
                self.session.add(order)
                await self.session.flush()
        except IntegrityError as exc:
            if "uq_orders_number" not in str(exc.orig):
                raise
            return False
        return True

    async def add_all(
        self, rows: list[SellerOrder] | list[OrderItem] | list[OrderStatusEvent]
    ) -> None:
        self.session.add_all(rows)
        await self.session.flush()

    async def flush(self) -> None:
        await self.session.flush()

    async def get_for_user(
        self, user_id: uuid.UUID, number: str, *, lock: bool = False
    ) -> Order | None:
        query = select(Order).where(Order.user_id == user_id, Order.number == number)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def get_by_id(self, order_id: uuid.UUID, *, lock: bool = False) -> Order | None:
        query = select(Order).where(Order.id == order_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def get_by_number(self, number: str) -> Order | None:
        return (
            await self.session.execute(select(Order).where(Order.number == number))
        ).scalar_one_or_none()

    async def seller_order_by_number(self, number: str) -> SellerOrder | None:
        return (
            await self.session.execute(select(SellerOrder).where(SellerOrder.number == number))
        ).scalar_one_or_none()

    async def seller_orders(self, order_ids: list[uuid.UUID]) -> list[SellerOrder]:
        """In parcel order (-A, -B, ...)."""
        if not order_ids:
            return []
        result = await self.session.execute(
            select(SellerOrder)
            .where(SellerOrder.order_id.in_(order_ids))
            .order_by(func.length(SellerOrder.number), SellerOrder.number)
            .execution_options(populate_existing=True)
        )
        return list(result.scalars())

    async def items(self, seller_order_ids: list[uuid.UUID]) -> list[OrderItem]:
        if not seller_order_ids:
            return []
        result = await self.session.execute(
            select(OrderItem)
            .where(OrderItem.seller_order_id.in_(seller_order_ids))
            .order_by(OrderItem.created_at, OrderItem.sku)
        )
        return list(result.scalars())

    async def events(self, seller_order_ids: list[uuid.UUID]) -> list[OrderStatusEvent]:
        if not seller_order_ids:
            return []
        # no event is older than its parcel (a day of slack): older months are not looked at
        since = (
            select(func.min(SellerOrder.created_at) - timedelta(days=1))
            .where(SellerOrder.id.in_(seller_order_ids))
            .scalar_subquery()
        )
        result = await self.session.execute(
            select(OrderStatusEvent)
            .where(
                OrderStatusEvent.seller_order_id.in_(seller_order_ids),
                OrderStatusEvent.created_at >= since,
            )
            .order_by(OrderStatusEvent.created_at, OrderStatusEvent.id)
        )
        return list(result.scalars())

    async def page_for_user(
        self, user_id: uuid.UUID, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[Order]:
        """Newest first."""
        query = select(Order).where(Order.user_id == user_id)
        if after is not None:
            query = query.where(tuple_(Order.placed_at, Order.id) < after)
        query = query.order_by(Order.placed_at.desc(), Order.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def flash_units(self, user_id: uuid.UUID, flash_item_id: uuid.UUID) -> int:
        """Units of this flash offer the person has in orders that were not cancelled."""
        query = (
            select(func.coalesce(func.sum(OrderItem.qty), 0))
            .join(SellerOrder, SellerOrder.id == OrderItem.seller_order_id)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(
                Order.user_id == user_id,
                OrderItem.flash_sale_item_id == flash_item_id,
                SellerOrder.status != "cancelled",
            )
        )
        return int((await self.session.execute(query)).scalar_one())

    # ------------------------------------------------------------------ one shop's parcels
    async def unpaid_overdue(self, now: datetime, limit: int) -> list[uuid.UUID]:
        query = (
            select(Order.id)
            .where(
                Order.pay_by.is_not(None),
                Order.pay_by <= now,
                Order.payment_status == "unpaid",
                Order.status != "cancelled",
            )
            .order_by(Order.pay_by)
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())

    async def order_numbers(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not ids:
            return {}
        query = select(Order.id, Order.number).where(Order.id.in_(ids))
        return {i: n for i, n in (await self.session.execute(query)).all()}

    async def seller_page(
        self,
        seller_id: uuid.UUID,
        statuses: Sequence[str] | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
        search: str | None = None,
    ) -> list[tuple[SellerOrder, Order]]:
        """Newest first. The shop filter is part of the query itself. `search` looks for the words
        in the parcel number and the customer's name."""
        query = (
            select(SellerOrder, Order)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(SellerOrder.seller_id == seller_id, _paid_or_cash())
        )
        if statuses:
            query = query.where(SellerOrder.status.in_(statuses))
        if search:
            like = contains(search)
            query = query.where(
                or_(
                    SellerOrder.number.ilike(like, escape=LIKE_ESCAPE),
                    Order.ship_name.ilike(like, escape=LIKE_ESCAPE),
                )
            )
        if after is not None:
            query = query.where(tuple_(Order.placed_at, SellerOrder.id) < after)
        query = query.order_by(Order.placed_at.desc(), SellerOrder.id.desc()).limit(limit)
        return [(row[0], row[1]) for row in (await self.session.execute(query)).all()]

    async def seller_order_for(
        self, seller_id: uuid.UUID, number: str
    ) -> tuple[SellerOrder, Order] | None:
        row = (
            await self.session.execute(
                select(SellerOrder, Order)
                .join(Order, Order.id == SellerOrder.order_id)
                .where(
                    SellerOrder.seller_id == seller_id,
                    SellerOrder.number == number,
                    _paid_or_cash(),
                )
                .execution_options(populate_existing=True)
            )
        ).first()
        return None if row is None else (row[0], row[1])

    async def seller_order_by_id(self, seller_order_id: uuid.UUID) -> SellerOrder | None:
        return (
            await self.session.execute(
                select(SellerOrder)
                .where(SellerOrder.id == seller_order_id)
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()

    async def seller_sales(self, seller_id: uuid.UUID, since: datetime) -> tuple[int, int]:
        """(parcels, goods value after discount) placed since then, cancelled ones left out."""
        query = (
            select(
                func.count(),
                func.coalesce(
                    func.sum(SellerOrder.subtotal_poisha - SellerOrder.discount_poisha), 0
                ),
            )
            .select_from(SellerOrder)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(
                SellerOrder.seller_id == seller_id,
                SellerOrder.status != "cancelled",
                Order.placed_at >= since,
                _paid_or_cash(),
            )
        )
        count, total = (await self.session.execute(query)).one()
        return int(count), int(total)

    async def seller_sales_by_day(
        self, seller_id: uuid.UUID, since: datetime, timezone: str
    ) -> dict[date, tuple[int, int]]:
        """{local day: (parcels, goods value after discount)} placed since then, cancelled left out."""
        day = func.date(func.timezone(timezone, Order.placed_at)).label("day")
        query = (
            select(
                day,
                func.count(),
                func.coalesce(
                    func.sum(SellerOrder.subtotal_poisha - SellerOrder.discount_poisha), 0
                ),
            )
            .select_from(SellerOrder)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(
                SellerOrder.seller_id == seller_id,
                SellerOrder.status != "cancelled",
                Order.placed_at >= since,
                _paid_or_cash(),
            )
            .group_by(day)
        )
        return {d: (int(c), int(t)) for d, c, t in (await self.session.execute(query)).all()}

    async def seller_open_earnings(self, seller_id: uuid.UUID) -> tuple[int, int]:
        """(parcels not yet delivered, what the shop gets from them after commission). Cancelled
        and failed parcels are not open."""
        query = (
            select(
                func.count(),
                func.coalesce(
                    func.sum(
                        SellerOrder.subtotal_poisha
                        - SellerOrder.discount_poisha
                        - SellerOrder.commission_poisha
                    ),
                    0,
                ),
            )
            .select_from(SellerOrder)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(
                SellerOrder.seller_id == seller_id,
                SellerOrder.status.in_(OPEN_PARCEL_STATUSES),
                _paid_or_cash(),
            )
        )
        count, total = (await self.session.execute(query)).one()
        return int(count), int(total)

    async def seller_count(self, seller_id: uuid.UUID, status: str) -> int:
        query = (
            select(func.count())
            .select_from(SellerOrder)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(
                SellerOrder.seller_id == seller_id,
                SellerOrder.status == status,
                _paid_or_cash(),
            )
        )
        return int((await self.session.execute(query)).scalar_one())

    async def delivered_ids(self, since: datetime) -> list[uuid.UUID]:
        query = (
            select(SellerOrder.id)
            .where(SellerOrder.status == "delivered", SellerOrder.cash_collected_at >= since)
            .order_by(SellerOrder.cash_collected_at)
        )
        return list((await self.session.execute(query)).scalars())

    async def parcels_with_orders(self, ids: list[uuid.UUID]) -> list[tuple[SellerOrder, Order]]:
        if not ids:
            return []
        query = (
            select(SellerOrder, Order)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(SellerOrder.id.in_(ids))
        )
        return [(parcel, order) for parcel, order in (await self.session.execute(query)).all()]

    async def parcel_numbers(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not ids:
            return {}
        query = select(SellerOrder.id, SellerOrder.number).where(SellerOrder.id.in_(ids))
        return {i: n for i, n in (await self.session.execute(query)).all()}

    async def item(self, item_id: uuid.UUID) -> OrderItem | None:
        return await self.session.get(OrderItem, item_id)

    async def item_labels(
        self, item_ids: list[uuid.UUID]
    ) -> list[tuple[OrderItem, SellerOrder, Order]]:
        if not item_ids:
            return []
        query = (
            select(OrderItem, SellerOrder, Order)
            .join(SellerOrder, SellerOrder.id == OrderItem.seller_order_id)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(OrderItem.id.in_(item_ids))
        )
        return [(i, p, o) for i, p, o in (await self.session.execute(query)).all()]

    # ------------------------------------------------------------------ admin and reports
    async def admin_page(
        self,
        status: str | None,
        number: str | None,
        phone: str | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Order]:
        query = select(Order)
        if status:
            query = query.where(Order.status == status)
        # One SELECT per thing searched, so each uses its own trigram index; an OR across the
        # two tables would read every order.
        wanted = []
        if number:
            like = f"%{number}%"
            wanted.append(select(Order.id).where(Order.number.ilike(like)))
            wanted.append(select(SellerOrder.order_id).where(SellerOrder.number.ilike(like)))
        if phone:
            wanted.append(select(Order.id).where(Order.ship_phone.like(f"%{phone}%")))
        if wanted:
            query = query.where(Order.id.in_(union(*wanted)))
        if after:
            query = query.where(tuple_(Order.placed_at, Order.id) < tuple_(*after))
        query = query.order_by(Order.placed_at.desc(), Order.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def placed_between(self, since: datetime, until: datetime, limit: int) -> list[Order]:
        query = (
            select(Order)
            .where(Order.placed_at >= since, Order.placed_at < until)
            .order_by(Order.placed_at, Order.id)
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())

    async def report(
        self, since: datetime, until: datetime
    ) -> tuple[int, int, dict[str, int], dict[uuid.UUID, int], dict[uuid.UUID, int]]:
        placed = (Order.placed_at >= since, Order.placed_at < until, _paid_or_cash())
        count = (await self.session.execute(select(func.count()).where(*placed))).scalar_one()
        gmv = (
            await self.session.execute(
                select(func.coalesce(func.sum(Order.total_poisha), 0)).where(
                    *placed, Order.status != "cancelled"
                )
            )
        ).scalar_one()
        parcels = await self.session.execute(
            select(SellerOrder.status, func.count())
            .join(Order, Order.id == SellerOrder.order_id)
            .where(*placed)
            .group_by(SellerOrder.status)
        )
        sellers = await self.session.execute(
            select(SellerOrder.seller_id, func.sum(SellerOrder.subtotal_poisha))
            .join(Order, Order.id == SellerOrder.order_id)
            .where(*placed, SellerOrder.status != "cancelled")
            .group_by(SellerOrder.seller_id)
        )
        variants = await self.session.execute(
            select(OrderItem.variant_id, func.sum(OrderItem.line_total_poisha))
            .join(SellerOrder, SellerOrder.id == OrderItem.seller_order_id)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(*placed, SellerOrder.status != "cancelled")
            .group_by(OrderItem.variant_id)
        )
        return (
            int(count),
            int(gmv),
            {status: int(n) for status, n in parcels.all()},
            {seller: int(total) for seller, total in sellers.all()},
            {variant: int(total) for variant, total in variants.all()},
        )

    async def parcel_history(
        self, since: datetime
    ) -> list[tuple[uuid.UUID, uuid.UUID, str, datetime, datetime | None]]:
        """(parcel, shop, status, ordered at, handed to the courier at) of recent parcels."""
        handed = (
            select(
                OrderStatusEvent.seller_order_id.label("parcel"),
                func.min(OrderStatusEvent.created_at).label("at"),
            )
            .where(
                OrderStatusEvent.to_status == "handed_to_courier",
                # an order placed since then was handed over after that too
                OrderStatusEvent.created_at >= since - timedelta(days=1),
            )
            .group_by(OrderStatusEvent.seller_order_id)
            .subquery()
        )
        query = (
            select(
                SellerOrder.id,
                SellerOrder.seller_id,
                SellerOrder.status,
                Order.placed_at,
                handed.c.at,
            )
            .join(Order, Order.id == SellerOrder.order_id)
            .outerjoin(handed, handed.c.parcel == SellerOrder.id)
            .where(Order.placed_at >= since, SellerOrder.status != "cancelled", _paid_or_cash())
        )
        return [tuple(row) for row in (await self.session.execute(query)).all()]

    async def delivered_items(
        self,
        user_id: uuid.UUID,
        *,
        seller_order_number: str | None = None,
        product_id: uuid.UUID | None = None,
        limit: int = 200,
    ) -> list[tuple[OrderItem, SellerOrder, Order]]:
        """The user's items whose parcel was delivered, newest delivery first."""
        query = (
            select(OrderItem, SellerOrder, Order)
            .join(SellerOrder, SellerOrder.id == OrderItem.seller_order_id)
            .join(Order, Order.id == SellerOrder.order_id)
            .where(Order.user_id == user_id, SellerOrder.status == "delivered")
        )
        if seller_order_number:
            query = query.where(SellerOrder.number == seller_order_number)
        if product_id:
            query = query.where(OrderItem.product_id == product_id)
        query = query.order_by(SellerOrder.cash_collected_at.desc(), OrderItem.id).limit(limit)
        return [(i, p, o) for i, p, o in (await self.session.execute(query)).all()]
