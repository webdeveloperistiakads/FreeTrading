"""Business rules for orders; the only place other modules may call.

Phase: 4

Money rules
  - One delivery fee per order, shared over its parcels. A voucher discount is shared over the
    shops it applies to. When a parcel is cancelled, its goods and discount leave the order and
    its delivery share moves to the parcels that are left, so the rider collects the new total.
  - Stock is held (reserved) when the order is placed, released when a parcel is cancelled or
    comes back, and leaves the shelf when it is delivered.
  - An online order waits for its money: shops do not see it, only cancelling is possible, and
    after pay_by it is cancelled. Once paid the rider collects nothing, and a parcel that is
    cancelled or comes back is written on the admin's list as money to send back.
Locks are always taken in the order: order row, variant rows (by id), flash rows, payment.
"""

import logging
import re
import secrets
import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from functools import partial
from typing import Any
from zoneinfo import ZoneInfo

from app.core import events
from app.core.config import get_settings
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.phone import mask_phone, normalize_phone
from app.core.storage_urls import public_url
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.catalog.service import CatalogService
from app.modules.invoices.schemas import InvoiceData, InvoiceLine, InvoiceStatus
from app.modules.invoices.service import InvoicesService
from app.modules.orders.exceptions import (
    AwaitingPayment,
    NotCancellable,
    OrderNotFound,
    OrderNumberUnavailable,
)
from app.modules.orders.models import Order, OrderItem, OrderStatusEvent, SellerOrder
from app.modules.orders.repository import OrdersRepository
from app.modules.orders.schemas import (
    AddressSnapshotOut,
    AdminItem,
    AdminOrderDetail,
    AdminOrderRow,
    AdminParcel,
    DayFigures,
    DeliveredItem,
    InvoiceLinkOut,
    ItemLabel,
    NewOrder,
    OrderDetail,
    OrderItemOut,
    OrderPaymentFacts,
    OrderSummary,
    PaidParcel,
    ParcelForShipping,
    ParcelMoney,
    PlacedOrder,
    RefundItem,
    SalesFigures,
    SalesReport,
    SellerOrderDetail,
    SellerOrderOut,
    SellerOrderSummary,
    SellerStats,
    TimelineEvent,
    TrackOut,
    TrackShipment,
)
from app.modules.orders.state_machine import CANCELLABLE, MOVES, check_move, overall_status
from app.modules.payments.service import PaymentsService
from app.modules.promotions.service import PromotionsService, split_discount
from app.modules.sellers.schemas import SellerContext, ShopStats
from app.modules.sellers.service import SellersService, require_permission

logger = logging.getLogger("freya.orders")

ORDER_PLACED = "order_placed"
ORDER_CHANGED = "order_changed"
ORDER_DELIVERED = "order_delivered"
PARCEL_DELIVERED = "parcel_delivered"
ORDER_PAID = "order_paid"

WAITING_LABEL = "Waiting for payment"
METHOD_LABELS = {"cod": "Cash on delivery", "bkash": "bKash", "nagad": "Nagad"}

FEE_FIXED = ("delivered", "delivery_failed", "returned_to_seller")

ZONE_LABELS = {"inside_dhaka": "Inside Dhaka", "outside_dhaka": "Outside Dhaka"}
# Latest expected delivery, in days after the order.
ETA_DAYS = {"inside_dhaka": 2, "outside_dhaka": 5}

PARCEL_LABELS = {
    "pending": "Order placed",
    "confirmed": "Confirmed by the shop",
    "packed": "Packed",
    "handed_to_courier": "With the courier",
    "out_for_delivery": "Out for delivery",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
    "delivery_failed": "Delivery failed",
    "returned_to_seller": "Returned to the shop",
}
ORDER_LABELS = {
    "pending": "Order placed",
    "confirmed": "Confirmed",
    "processing": "Being prepared",
    "shipped": "With the courier",
    "out_for_delivery": "Out for delivery",
    "partially_delivered": "Partly delivered",
    "delivered": "Delivered",
    "delivery_failed": "Delivery failed",
    "returned": "Returned",
    "cancelled": "Cancelled",
}
MONEY_MOVES = frozenset({"cancelled", "delivered", "returned_to_seller"})
# The usual way of a parcel, and where each courier status leads on it.
DELIVERY_PATH = (
    "pending",
    "confirmed",
    "packed",
    "handed_to_courier",
    "out_for_delivery",
    "delivered",
)
COURIER_TARGETS = {
    "picked": "handed_to_courier",
    "in_transit": "handed_to_courier",
    "out_for_delivery": "out_for_delivery",
    "delivered": "delivered",
    "failed": "delivery_failed",
    "returned": "returned_to_seller",
}
SELLER_MOVES = {"confirm": "confirmed", "pack": "packed", "cancel": "cancelled"}


def courier_steps(current: str, courier_status: str) -> list[str]:
    """The moves that bring a parcel from `current` to what the courier says, in order. Couriers
    skip messages, so missed steps are filled in. Empty when there is nothing to do: an old or
    repeated message, a parcel that is not with the courier yet, or one that is finished."""
    target = COURIER_TARGETS.get(courier_status)
    if target is None or current in ("pending", "confirmed", "cancelled"):
        return []
    if current in ("delivered", "returned_to_seller"):
        return []
    if target in ("delivery_failed", "returned_to_seller"):
        failure = ["delivery_failed", "returned_to_seller"]
        way = list(DELIVERY_PATH[DELIVERY_PATH.index("packed") + 1 : -1]) + failure
        end = way.index(target)
        start = way.index(current) + 1 if current in way else 0
        return way[start : end + 1]
    if current == "delivery_failed":
        return []  # only "returned" can follow a failed delivery (state machine)
    start, end = DELIVERY_PATH.index(current), DELIVERY_PATH.index(target)
    return list(DELIVERY_PATH[start + 1 : end + 1])


SHIPPED = frozenset(
    {"handed_to_courier", "out_for_delivery", "delivered", "delivery_failed", "returned_to_seller"}
)


def parcel_letters(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(ord("A") + rest) + letters
    return letters


def commission_for(amount_poisha: int, basis_points: int) -> int:
    """Rounded to the nearest poisha, half up, in whole numbers."""
    return (amount_poisha * basis_points + 5000) // 10_000


def share_evenly(total: int, count: int) -> list[int]:
    """Split a fee into `count` whole parts that add up exactly (the first takes the remainder)."""
    if count <= 0:
        return []
    base, rest = divmod(total, count)
    return [base + (1 if i < rest else 0) for i in range(count)]


def awaiting_payment(order: Order) -> bool:
    """An online order whose money has not arrived."""
    return order.payment_method != "cod" and order.payment_status == "unpaid"


def prepaid(order: Order) -> bool:
    return order.payment_method != "cod" and order.payment_status != "unpaid"


def _label(order: Order, labels: dict[str, str], status: str) -> str:
    if status == "pending" and awaiting_payment(order):
        return WAITING_LABEL
    return labels[status]


def _local(moment: datetime) -> datetime:
    return moment.astimezone(ZoneInfo(get_settings().TIMEZONE))


def estimated_delivery(placed_at: datetime, zone: str) -> date:
    return _local(placed_at).date() + timedelta(days=ETA_DAYS.get(zone, 5))


class OrdersService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        repo: OrdersRepository,
        catalog: CatalogService,
        promotions: PromotionsService,
        payments: PaymentsService,
        sellers: SellersService,
        invoices: InvoicesService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.catalog = catalog
        self.promotions = promotions
        self.payments = payments
        self.sellers = sellers
        self.invoices = invoices
        self.admin = admin

    # ------------------------------------------------------------------ placing
    async def flash_units_bought(self, user_id: uuid.UUID, flash_item_id: uuid.UUID) -> int:
        return await self.repo.flash_units(user_id, flash_item_id)

    async def _insert_numbered(self, order: Order) -> None:
        """FT-YYMMDD-NNNN, a random number so order counts are not visible. Retries on a clash,
        and grows to 6 digits if a day ever fills up."""
        day = _local(datetime.now(UTC)).strftime("%y%m%d")
        for attempt in range(30):
            digits = 4 if attempt < 15 else 6
            order.number = f"FT-{day}-{secrets.randbelow(10**digits):0{digits}d}"
            if await self.repo.try_add_order(order):
                return
        raise OrderNumberUnavailable

    async def create_order(self, new: NewOrder) -> PlacedOrder:
        """Write the order, one seller order per shop, the items, the first status events, the
        payment and the invoice. The caller has already locked and reserved the stock."""
        by_seller: dict[uuid.UUID, list[Any]] = {}
        for item in new.items:
            by_seller.setdefault(item.seller_id, []).append(item)
        subtotals = {
            seller: sum(i.unit_price_poisha * i.qty for i in items)
            for seller, items in by_seller.items()
        }
        subtotal = sum(subtotals.values())
        discount = sum(new.discount_by_seller.get(seller, 0) for seller in by_seller)
        total = subtotal + new.delivery_fee_poisha - discount

        order = Order(
            id=new.id,
            user_id=new.user_id,
            subtotal_poisha=subtotal,
            delivery_fee_poisha=new.delivery_fee_poisha,
            discount_poisha=discount,
            total_poisha=total,
            coupon_id=new.coupon_id,
            ship_name=new.address.name,
            ship_phone=new.address.phone,
            ship_division=new.address.division,
            ship_district=new.address.district,
            ship_upazila=new.address.upazila,
            ship_area=new.address.area,
            ship_line=new.address.line,
            delivery_zone=new.delivery_zone,
            note=new.note,
            status="pending",
            payment_method=new.payment_method,
            payment_status="unpaid",
            placed_at=datetime.now(UTC),
        )
        if new.payment_method != "cod":
            order.pay_by = order.placed_at + timedelta(minutes=get_settings().PAYMENT_HOLD_MINUTES)
        await self._insert_numbered(order)

        fees = share_evenly(new.delivery_fee_poisha, len(by_seller))
        shops = await self.sellers.contacts(list(by_seller))
        default_rate = get_settings().DEFAULT_COMMISSION_BPS
        rates = {
            seller: shops[seller].commission_bps if seller in shops else default_rate
            for seller in by_seller
        }
        parcels = [
            SellerOrder(
                id=uuid.uuid4(),
                order_id=order.id,
                seller_id=seller,
                number=f"{order.number}-{parcel_letters(index)}",
                status="pending",
                subtotal_poisha=subtotals[seller],
                delivery_fee_poisha=fees[index],
                discount_poisha=new.discount_by_seller.get(seller, 0),
                commission_poisha=commission_for(subtotals[seller], rates[seller]),
                commission_bps=rates[seller],
            )
            for index, seller in enumerate(by_seller)
        ]
        await self.repo.add_all(parcels)
        await self.repo.add_all(
            [
                OrderItem(
                    seller_order_id=parcel.id,
                    product_id=i.product_id,
                    variant_id=i.variant_id,
                    flash_sale_item_id=i.flash_sale_item_id,
                    product_name=i.product_name,
                    product_slug=i.product_slug,
                    variant_name=i.variant_name,
                    sku=i.sku,
                    image_key=i.image_key,
                    unit_price_poisha=i.unit_price_poisha,
                    list_price_poisha=max(i.list_price_poisha, i.unit_price_poisha),
                    qty=i.qty,
                    line_total_poisha=i.unit_price_poisha * i.qty,
                    return_days=i.return_days,
                    needs_prescription=i.needs_prescription,
                    prescription_id=i.prescription_id,
                )
                for parcel in parcels
                for i in by_seller[parcel.seller_id]
            ]
        )
        await self.repo.add_all(
            [
                OrderStatusEvent(
                    seller_order_id=parcel.id,
                    from_status=None,
                    to_status="pending",
                    actor_type="customer",
                    actor_id=new.user_id,
                )
                for parcel in parcels
            ]
        )
        if new.payment_method == "cod":
            await self.payments.create_cod(order.id, total)
        else:
            await self.payments.create_online(order.id, new.payment_method, total)
        await self.invoices.create(order.id, self._money_snapshot(order))
        return PlacedOrder(
            id=order.id,
            number=order.number,
            status=order.status,
            total_poisha=total,
            subtotal_poisha=subtotal,
            delivery_fee_poisha=new.delivery_fee_poisha,
            discount_poisha=discount,
            seller_order_numbers=[p.number for p in parcels],
            seller_ids=[p.seller_id for p in parcels],
            seller_order_amounts=[self.cod_amount(p) for p in parcels],
        )

    @staticmethod
    def cod_amount(parcel: SellerOrder) -> int:
        """What the rider collects for one parcel."""
        return parcel.subtotal_poisha - parcel.discount_poisha + parcel.delivery_fee_poisha

    @classmethod
    def due_amount(cls, order: Order, parcel: SellerOrder) -> int:
        """Cash the rider asks for: nothing when the order was paid online."""
        return 0 if prepaid(order) else cls.cod_amount(parcel)

    @staticmethod
    def _money_snapshot(order: Order) -> dict[str, Any]:
        return {
            "subtotal_poisha": order.subtotal_poisha,
            "delivery_fee_poisha": order.delivery_fee_poisha,
            "discount_poisha": order.discount_poisha,
            "total_poisha": order.total_poisha,
        }

    # ------------------------------------------------------------------ reading
    async def _require(self, user_id: uuid.UUID, number: str, *, lock: bool = False) -> Order:
        order = await self.repo.get_for_user(user_id, number.strip().upper(), lock=lock)
        if order is None:
            raise OrderNotFound
        return order

    async def list_orders(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> CursorPage[OrderSummary]:
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.page_for_user(user_id, after, limit + 1)
        page, more = rows[:limit], len(rows) > limit
        parcels = await self.repo.seller_orders([o.id for o in page])
        items = await self.repo.items([p.id for p in parcels])
        invoices = await self.invoices.numbers_for([o.id for o in page])
        summaries = []
        for order in page:
            own = [p for p in parcels if p.order_id == order.id]
            lines = [i for p in own for i in items if i.seller_order_id == p.id]
            first = lines[0]
            summaries.append(
                OrderSummary(
                    number=order.number,
                    status=order.status,
                    status_label=_label(order, ORDER_LABELS, order.status),
                    awaiting_payment=awaiting_payment(order) and order.status != "cancelled",
                    placed_at=order.placed_at,
                    total_poisha=order.total_poisha,
                    total_display=format_tk(order.total_poisha),
                    item_count=sum(i.qty for i in lines),
                    parcel_count=len(own),
                    first_item_name=first.product_name,
                    first_item_image_url=public_url(first.image_key),
                    invoice_number=invoices.get(order.id),
                )
            )
        next_cursor = (
            encode_keyset(page[-1].placed_at.isoformat(), str(page[-1].id)) if more else None
        )
        return CursorPage(items=summaries, next_cursor=next_cursor)

    @staticmethod
    def _can_pay(order: Order) -> bool:
        return (
            awaiting_payment(order)
            and order.status != "cancelled"
            and order.pay_by is not None
            and order.pay_by > datetime.now(UTC)
        )

    @staticmethod
    def _timeline(
        parcel_id: uuid.UUID, rows: list[OrderStatusEvent], *, notes: bool
    ) -> list[TimelineEvent]:
        return [
            TimelineEvent(
                status=e.to_status,
                label=PARCEL_LABELS[e.to_status],
                at=e.created_at,
                note=e.note if notes else None,
            )
            for e in rows
            if e.seller_order_id == parcel_id
        ]

    @staticmethod
    def _address(order: Order, *, hide_phone: bool = False) -> AddressSnapshotOut:
        """The delivery address as written on the order. `hide_phone`: a shop sees the whole number
        only while it hands the parcel to the courier (a packed parcel)."""
        return AddressSnapshotOut(
            name=order.ship_name,
            phone=mask_phone(order.ship_phone) if hide_phone else order.ship_phone,
            division=order.ship_division,
            district=order.ship_district,
            upazila=order.ship_upazila,
            area=order.ship_area,
            line=order.ship_line,
        )

    @staticmethod
    def _item_out(item: OrderItem) -> OrderItemOut:
        return OrderItemOut(
            product_id=item.product_id,
            variant_id=item.variant_id,
            product_slug=item.product_slug,
            product_name=item.product_name,
            variant_name=item.variant_name,
            sku=item.sku,
            image_url=public_url(item.image_key),
            qty=item.qty,
            unit_price_poisha=item.unit_price_poisha,
            unit_price_display=format_tk(item.unit_price_poisha),
            list_price_poisha=item.list_price_poisha,
            line_total_poisha=item.line_total_poisha,
            line_total_display=format_tk(item.line_total_poisha),
            return_days=item.return_days,
            needs_prescription=item.needs_prescription,
        )

    async def get_order(self, user_id: uuid.UUID, number: str) -> OrderDetail:
        return await self._detail(await self._require(user_id, number))

    async def _detail(self, order: Order) -> OrderDetail:
        parcels = await self.repo.seller_orders([order.id])
        ids = [p.id for p in parcels]
        items = await self.repo.items(ids)
        history = await self.repo.events(ids)
        shops = await self.sellers.get_summaries([p.seller_id for p in parcels])
        waiting = awaiting_payment(order)
        alive = sum(p.status != "cancelled" for p in parcels)
        out = []
        for parcel in parcels:
            shop = shops.get(parcel.seller_id)
            shipped = parcel.status in SHIPPED
            out.append(
                SellerOrderOut(
                    number=parcel.number,
                    status=parcel.status,
                    status_label=_label(order, PARCEL_LABELS, parcel.status),
                    seller_id=parcel.seller_id,
                    seller_slug=shop.slug if shop else "",
                    seller_name=shop.name if shop else "",
                    subtotal_poisha=parcel.subtotal_poisha,
                    subtotal_display=format_tk(parcel.subtotal_poisha),
                    delivery_fee_poisha=parcel.delivery_fee_poisha,
                    discount_poisha=parcel.discount_poisha,
                    # an unpaid order is cancelled whole: its payment is for the whole amount
                    can_cancel=parcel.status in CANCELLABLE and not (waiting and alive > 1),
                    cancelled_reason=parcel.cancelled_reason,
                    courier_name=parcel.courier_name if shipped else None,
                    tracking_code=parcel.tracking_code if shipped else None,
                    items=[self._item_out(i) for i in items if i.seller_order_id == parcel.id],
                    timeline=self._timeline(parcel.id, history, notes=True),
                )
            )
        invoices = await self.invoices.numbers_for([order.id])
        live = [p for p in parcels if p.status != "cancelled"]
        vat_rate_bps = await self.invoices.vat_rate(order.id)
        return OrderDetail(
            invoice_vat_rate_bps=vat_rate_bps,
            number=order.number,
            status=order.status,
            status_label=_label(order, ORDER_LABELS, order.status),
            awaiting_payment=waiting and order.status != "cancelled",
            can_pay=self._can_pay(order),
            pay_by=order.pay_by if waiting else None,
            placed_at=order.placed_at,
            estimated_delivery=estimated_delivery(order.placed_at, order.delivery_zone),
            delivery_zone=order.delivery_zone,
            address=self._address(order),
            note=order.note,
            subtotal_poisha=order.subtotal_poisha,
            subtotal_display=format_tk(order.subtotal_poisha),
            delivery_fee_poisha=order.delivery_fee_poisha,
            delivery_fee_display=format_tk(order.delivery_fee_poisha),
            discount_poisha=order.discount_poisha,
            discount_display=format_tk(order.discount_poisha),
            total_poisha=order.total_poisha,
            total_display=format_tk(order.total_poisha),
            payment=await self.payments.get(order.id),
            invoice_number=invoices.get(order.id),
            can_cancel=bool(live) and all(p.status in CANCELLABLE for p in live),
            seller_orders=out,
        )

    # ------------------------------------------------------------------ public tracking
    async def track(self, order_number: str, phone: str) -> TrackOut:
        """Number and delivery phone must both match. A wrong number and a wrong phone give the
        same answer, so neither can be guessed one at a time."""
        order = await self.repo.get_by_number(order_number.strip().upper())
        wanted = normalize_phone(phone)
        if order is None or wanted is None or order.ship_phone != wanted:
            raise OrderNotFound
        parcels = await self.repo.seller_orders([order.id])
        ids = [p.id for p in parcels]
        items = await self.repo.items(ids)
        history = await self.repo.events(ids)
        return TrackOut(
            order_number=order.number,
            status=order.status,
            status_label=_label(order, ORDER_LABELS, order.status),
            estimated_delivery=estimated_delivery(order.placed_at, order.delivery_zone),
            delivery_zone=order.delivery_zone,
            shipments=[
                TrackShipment(
                    number=p.number,
                    status=p.status,
                    status_label=_label(order, PARCEL_LABELS, p.status),
                    item_count=sum(i.qty for i in items if i.seller_order_id == p.id),
                    courier_name=p.courier_name if p.status in SHIPPED else None,
                    tracking_code=p.tracking_code if p.status in SHIPPED else None,
                    # no notes: they are free text and may hold personal details
                    timeline=self._timeline(p.id, history, notes=False),
                )
                for p in parcels
            ],
        )

    # ------------------------------------------------------------------ invoice
    async def invoice_data(self, order_id: uuid.UUID) -> InvoiceData:
        """What the invoice prints: the parcels that were not cancelled (all of them when the
        whole order was cancelled)."""
        order = await self.repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFound
        parcels = await self.repo.seller_orders([order.id])
        live = [p for p in parcels if p.status != "cancelled"] or parcels
        items = await self.repo.items([p.id for p in live])
        shops = await self.sellers.get_summaries([p.seller_id for p in live])
        lines = [
            InvoiceLine(
                title=i.product_name,
                sku=i.sku,
                variant=i.variant_name,
                return_days=i.return_days,
                qty=i.qty,
                unit_price_poisha=i.list_price_poisha,
                discount_poisha=(i.list_price_poisha - i.unit_price_poisha) * i.qty,
                amount_poisha=i.line_total_poisha,
            )
            for p in live
            for i in items
            if i.seller_order_id == p.id
        ]
        list_total = sum(line.unit_price_poisha * line.qty for line in lines)
        product_discount = sum(line.discount_poisha for line in lines)
        status: InvoiceStatus = "due"
        if order.status == "cancelled":
            status = "cancelled"
        elif order.payment_status == "paid":
            status = "paid"
        eta = estimated_delivery(order.placed_at, order.delivery_zone)
        payment = await self.payments.get(order.id)
        return InvoiceData(
            method=order.payment_method,
            method_label=METHOD_LABELS[order.payment_method],
            payment_reference=payment.reference if payment and prepaid(order) else None,
            order_number=order.number,
            status=status,
            customer_name=order.ship_name,
            customer_phone=order.ship_phone,
            address_line=order.ship_line,
            area=order.ship_area,
            district=order.ship_district,
            zone_label=ZONE_LABELS.get(order.delivery_zone, order.delivery_zone),
            sellers=[shops[p.seller_id].name for p in live if p.seller_id in shops],
            parcels=len(live),
            lines=lines,
            subtotal_poisha=list_total,
            discount_poisha=product_discount + order.discount_poisha,
            delivery_poisha=order.delivery_fee_poisha,
            total_poisha=order.total_poisha,
            placed_at=order.placed_at,
            estimated_delivery=eta.strftime("%d %b %Y"),
            note=order.note,
        )

    async def invoice_link(self, user_id: uuid.UUID, number: str) -> InvoiceLinkOut:
        order = await self._require(user_id, number)
        invoice_number, url, seconds = await self.invoices.download_link(
            order.id, partial(self.invoice_data, order.id)
        )
        return InvoiceLinkOut(invoice_number=invoice_number, url=url, expires_in_seconds=seconds)

    async def build_invoice(self, order_id: uuid.UUID) -> str:
        """The Celery task's work. Returns the storage key."""
        _, key = await self.invoices.ensure_pdf(order_id, partial(self.invoice_data, order_id))
        return key

    # ------------------------------------------------------------------ status moves
    async def cancel(
        self,
        user_id: uuid.UUID,
        number: str,
        reason: str,
        seller_order_number: str | None = None,
        *,
        actor_type: str = "customer",
        actor_id: uuid.UUID | None = None,
    ) -> OrderDetail:
        """The customer (or an admin for them) cancels one parcel, or every parcel. Only before
        the courier has it."""
        order = await self._require(user_id, number, lock=True)
        parcels = await self.repo.seller_orders([order.id])
        if seller_order_number:
            wanted = seller_order_number.strip().upper()
            targets = [p for p in parcels if p.number == wanted]
            if not targets:
                raise OrderNotFound
        else:
            targets = [p for p in parcels if p.status != "cancelled"]
            if not targets:
                raise NotCancellable("This order is already cancelled.")
        alive = [p for p in parcels if p.status != "cancelled"]
        if awaiting_payment(order) and len(targets) < len(alive):
            raise NotCancellable("Pay for the order first, or cancel the whole order.")
        for parcel in targets:
            if parcel.status not in CANCELLABLE:
                if parcel.status == "cancelled":
                    raise NotCancellable("This parcel is already cancelled.")
                raise NotCancellable(
                    "A parcel that is already with the courier cannot be cancelled."
                )
        await self._apply(
            order, parcels, targets, "cancelled", actor_type, actor_id or user_id, reason
        )
        return await self._detail(order)

    async def move_status(
        self,
        seller_order_number: str,
        status: str,
        *,
        actor_type: str,
        actor_id: uuid.UUID | None = None,
        note: str | None = None,
        courier_name: str | None = None,
        tracking_code: str | None = None,
        ip: str | None = None,
    ) -> OrderDetail:
        """Move one parcel along the state machine (admin now; sellers and couriers in Phase 5).
        Raises 409 invalid_status_move."""
        found = await self.repo.seller_order_by_number(seller_order_number.strip().upper())
        if found is None:
            raise OrderNotFound
        order = await self.repo.get_by_id(found.order_id, lock=True)
        assert order is not None  # noqa: S101
        parcels = await self.repo.seller_orders([order.id])
        parcel = next(p for p in parcels if p.id == found.id)
        before = {"status": parcel.status}
        if awaiting_payment(order):
            raise AwaitingPayment
        if courier_name:
            parcel.courier_name = courier_name
        if tracking_code:
            parcel.tracking_code = tracking_code
        await self._apply(order, parcels, [parcel], status, actor_type, actor_id, note)
        if actor_type == "admin":
            await self.admin.record_audit(
                action="seller_order.status",
                entity_type="seller_order",
                entity_id=str(parcel.id),
                actor_user_id=actor_id,
                actor_role="admin",
                before=before,
                after={"status": status, "order_total_poisha": order.total_poisha},
                ip=ip,
            )
        return await self._detail(order)

    async def _apply(
        self,
        order: Order,
        parcels: list[SellerOrder],
        targets: list[SellerOrder],
        status: str,
        actor_type: str,
        actor_id: uuid.UUID | None,
        note: str | None,
        *,
        notify: bool = True,
    ) -> None:
        for parcel in targets:
            check_move(parcel.status, status)
        total_before = order.total_poisha
        items = await self.repo.items([p.id for p in targets])
        stock_lines = [(i.variant_id, i.qty) for i in items]
        # stock first (variant locks), then flash rows
        if status in ("cancelled", "returned_to_seller"):
            reason = "order_cancelled" if status == "cancelled" else "order_returned"
            await self.catalog.release_stock(
                stock_lines, reason, reference_id=order.id, actor_id=actor_id
            )
            for item in sorted(items, key=lambda i: str(i.flash_sale_item_id)):
                if item.flash_sale_item_id:
                    await self.promotions.release_flash(item.flash_sale_item_id, item.qty)
        elif status == "delivered":
            await self.catalog.consume_stock(stock_lines)
            for parcel in targets:  # the ledger writes the shop's sale after the commit
                await events.publish(PARCEL_DELIVERED, {"seller_order_id": str(parcel.id)})

        history = []
        for parcel in targets:
            history.append(
                OrderStatusEvent(
                    seller_order_id=parcel.id,
                    from_status=parcel.status,
                    to_status=status,
                    actor_type=actor_type,
                    actor_id=actor_id,
                    note=note,
                )
            )
            parcel.status = status
            if status == "cancelled":
                parcel.cancelled_reason = note
            if status == "delivered":  # the rider took this parcel's cash (none if paid online)
                parcel.cash_collected_poisha = self.due_amount(order, parcel)
                parcel.cash_collected_at = datetime.now(UTC)
        await self.repo.add_all(history)

        order.status = overall_status(p.status for p in parcels)
        if status == "cancelled":
            await self._reprice(order, parcels)
        await self._settle_payment(order, parcels)
        await self.repo.flush()
        if prepaid(order):
            await self._note_money_to_return(order, parcels, targets, status, total_before)
        if status in MONEY_MOVES:  # the amounts or the payment status on the invoice changed
            await self.invoices.update_totals(order.id, self._money_snapshot(order))
        await events.publish(
            ORDER_CHANGED,
            {
                "order_id": str(order.id),
                "status": status,
                # False for a step a courier message skipped over: no text message for it
                "notify": notify,
                "phone": order.ship_phone,
                "prepaid": prepaid(order),
                "parcels": [
                    {
                        "seller_order_id": str(p.id),
                        "number": p.number,
                        "courier_name": p.courier_name,
                        "tracking_code": p.tracking_code,
                        "cod_amount_display": format_tk(self.due_amount(order, p)),
                    }
                    for p in targets
                ],
            },
        )
        if order.status == "delivered":
            await events.publish(ORDER_DELIVERED, {"order_id": str(order.id)})

    async def _reprice(self, order: Order, parcels: list[SellerOrder]) -> None:
        """Take cancelled parcels out of the amounts. A fully cancelled order keeps its amounts
        as the record of what was ordered."""
        live = [p for p in parcels if p.status != "cancelled"]
        if not live:
            if order.coupon_id:
                await self.promotions.release_coupon(order.id)
            return
        for parcel in parcels:
            if parcel.status == "cancelled":
                parcel.delivery_fee_poisha = 0
        # A parcel that already has a courier booking or has reached the door keeps its share: the
        # rider was told that amount (or has collected it).
        waiting = [p for p in live if p.status not in FEE_FIXED and not p.tracking_code]
        if waiting:
            fixed = sum(p.delivery_fee_poisha for p in live if p not in waiting)
            fees = share_evenly(order.delivery_fee_poisha - fixed, len(waiting))
            for parcel, fee in zip(waiting, fees, strict=True):
                parcel.delivery_fee_poisha = fee
        order.delivery_fee_poisha = sum(p.delivery_fee_poisha for p in live)
        order.subtotal_poisha = sum(p.subtotal_poisha for p in live)
        order.discount_poisha = sum(p.discount_poisha for p in live)
        order.total_poisha = (
            order.subtotal_poisha + order.delivery_fee_poisha - order.discount_poisha
        )
        if order.coupon_id:
            await self.promotions.change_redemption(order.id, order.discount_poisha)

    async def _note_money_to_return(
        self,
        order: Order,
        parcels: list[SellerOrder],
        targets: list[SellerOrder],
        status: str,
        total_before: int,
    ) -> None:
        """Paid online, and something will not reach the customer: the admin sends it back."""
        if status == "cancelled":
            # what the order got cheaper by; a fully cancelled order keeps its amounts
            gone = all(p.status == "cancelled" for p in parcels)
            amount = total_before if gone else total_before - order.total_poisha
            names = ", ".join(sorted(p.number for p in targets))
            await self.payments.refund_due(
                order.id, f"cancelled:{targets[0].id}", amount, f"Paid, then cancelled: {names}"
            )
        elif status == "returned_to_seller":
            for parcel in targets:
                await self.payments.refund_due(
                    order.id,
                    f"returned:{parcel.id}",
                    self.cod_amount(parcel),
                    f"Paid, but {parcel.number} came back undelivered",
                )

    async def _settle_payment(self, order: Order, parcels: list[SellerOrder]) -> None:
        """Each parcel's cash is recorded when it is delivered (see _apply). The whole order is
        paid once every parcel that was not cancelled is finished and at least one was
        delivered. Parcels that came back are not paid for."""
        live = [p for p in parcels if p.status != "cancelled"]
        if order.payment_method != "cod":
            if not live:
                await self.payments.close_open(order.id, "cancelled")
            return  # its money arrives through the payment company, never with a parcel
        if not live:
            await self.payments.mark_failed(order.id)
            return
        if any(p.status not in ("delivered", "returned_to_seller") for p in live):
            await self.payments.change_amount(order.id, order.total_poisha)
            return
        delivered = [p for p in live if p.status == "delivered"]
        if not delivered:
            await self.payments.mark_failed(order.id)
            return
        amount = sum(p.cash_collected_poisha or 0 for p in delivered)
        await self.payments.mark_collected(order.id, amount)
        order.payment_status = "paid"

    # ------------------------------------------------------------------ the shop's side
    async def seller_list(
        self,
        context: SellerContext,
        statuses: Sequence[str] | None,
        cursor: str | None,
        limit: int,
        search: str | None = None,
    ) -> CursorPage[SellerOrderSummary]:
        require_permission(context, "orders")
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.seller_page(
            context.seller_id, statuses, after, limit + 1, (search or "").strip() or None
        )
        page, more = rows[:limit], len(rows) > limit
        items = await self.repo.items([parcel.id for parcel, _ in page])
        summaries = []
        for parcel, order in page:
            lines = [i for i in items if i.seller_order_id == parcel.id]
            amount = self.due_amount(order, parcel)
            summaries.append(
                SellerOrderSummary(
                    number=parcel.number,
                    status=parcel.status,
                    status_label=PARCEL_LABELS[parcel.status],
                    placed_at=order.placed_at,
                    customer_name=order.ship_name,
                    area=order.ship_area,
                    district=order.ship_district,
                    item_count=sum(i.qty for i in lines),
                    first_item_name=lines[0].product_name,
                    first_item_image_url=public_url(lines[0].image_key),
                    cod_amount_poisha=amount,
                    cod_amount_display=format_tk(amount),
                    paid_online=prepaid(order),
                    total_poisha=self.cod_amount(parcel),
                    total_display=format_tk(self.cod_amount(parcel)),
                    item_lines=len(lines),
                )
            )
        next_cursor = (
            encode_keyset(page[-1][1].placed_at.isoformat(), str(page[-1][0].id)) if more else None
        )
        return CursorPage(items=summaries, next_cursor=next_cursor)

    async def _seller_parcel(self, seller_id: uuid.UUID, number: str) -> tuple[SellerOrder, Order]:
        """Another shop's parcel is "not found": its existence is not revealed."""
        found = await self.repo.seller_order_for(seller_id, number.strip().upper())
        if found is None:
            raise OrderNotFound
        return found

    async def seller_get(self, context: SellerContext, number: str) -> SellerOrderDetail:
        require_permission(context, "orders")
        parcel, order = await self._seller_parcel(context.seller_id, number)
        items = await self.repo.items([parcel.id])
        history = await self.repo.events([parcel.id])
        money = context.is_owner or context.permissions.money
        actions: list[str] = []
        if parcel.status == "pending":
            actions.append("confirm")
        if parcel.status == "confirmed":
            actions.append("pack")
        if parcel.status == "packed":
            actions.append("book_courier")
        if parcel.status in CANCELLABLE:
            actions.append("cancel")
        amount = self.due_amount(order, parcel)
        shipped = parcel.status in SHIPPED
        return SellerOrderDetail(
            number=parcel.number,
            status=parcel.status,
            status_label=PARCEL_LABELS[parcel.status],
            placed_at=order.placed_at,
            address=self._address(order, hide_phone=parcel.status != "packed"),
            note=order.note,
            delivery_zone=order.delivery_zone,
            items=[self._item_out(i) for i in items],
            subtotal_poisha=parcel.subtotal_poisha,
            subtotal_display=format_tk(parcel.subtotal_poisha),
            discount_poisha=parcel.discount_poisha,
            delivery_fee_poisha=parcel.delivery_fee_poisha,
            cod_amount_poisha=amount,
            cod_amount_display=format_tk(amount),
            paid_online=prepaid(order),
            commission_poisha=parcel.commission_poisha if money else None,
            earnings_poisha=parcel.subtotal_poisha
            - parcel.discount_poisha
            - parcel.commission_poisha
            if money
            else None,
            cancelled_reason=parcel.cancelled_reason,
            cash_collected_poisha=parcel.cash_collected_poisha if money else None,
            cash_collected_at=parcel.cash_collected_at,
            courier_name=parcel.courier_name if shipped else None,
            tracking_code=parcel.tracking_code if shipped else None,
            actions=actions,
            timeline=self._timeline(parcel.id, history, notes=True),
        )

    async def seller_move(
        self,
        context: SellerContext,
        number: str,
        action: str,
        reason: str | None = None,
        ip: str | None = None,
    ) -> SellerOrderDetail:
        """Confirm, pack or cancel one of the shop's own parcels, through the state machine."""
        require_permission(context, "orders")
        found, _ = await self._seller_parcel(context.seller_id, number)
        order = await self.repo.get_by_id(found.order_id, lock=True)
        assert order is not None  # noqa: S101
        parcels = await self.repo.seller_orders([order.id])
        parcel = next(p for p in parcels if p.id == found.id)
        before = parcel.status
        status = SELLER_MOVES[action]
        await self._apply(order, parcels, [parcel], status, "seller", context.user.id, reason)
        if status == "cancelled":  # it changes what the customer pays
            await self.admin.record_audit(
                action="seller_order.cancel",
                entity_type="seller_order",
                entity_id=str(parcel.id),
                actor_user_id=context.user.id,
                actor_role=f"seller_{context.role}",
                before={"status": before},
                after={"status": status, "reason": reason},
                ip=ip,
            )
        return await self.seller_get(context, number)

    # ------------------------------------------------------------------ couriers
    async def _parcel_for_shipping(self, parcel: SellerOrder) -> ParcelForShipping:
        order = await self.repo.get_by_id(parcel.order_id)
        assert order is not None  # noqa: S101
        items = await self.repo.items([parcel.id])
        return ParcelForShipping(
            seller_order_id=parcel.id,
            seller_id=parcel.seller_id,
            number=parcel.number,
            status=parcel.status,
            cod_amount_poisha=self.due_amount(order, parcel),
            recipient_name=order.ship_name,
            recipient_phone=order.ship_phone,
            address=order.ship_line,
            area=order.ship_area,
            upazila=order.ship_upazila,
            district=order.ship_district,
            description=", ".join(f"{i.product_name} x{i.qty}" for i in items),
            quantity=sum(i.qty for i in items),
            variant_quantities=[(i.variant_id, i.qty) for i in items],
        )

    async def parcel_of_seller(
        self, seller_id: uuid.UUID, number: str, *, lock: bool = False
    ) -> ParcelForShipping:
        """One of the shop's parcels (404 otherwise). lock=True: nobody cancels it while we
        book a courier."""
        parcel, order = await self._seller_parcel(seller_id, number)
        if lock:
            await self.repo.get_by_id(order.id, lock=True)
            fresh = await self.repo.seller_order_by_id(parcel.id)
            assert fresh is not None  # noqa: S101
            parcel = fresh
        return await self._parcel_for_shipping(parcel)

    async def parcel_for_shipping(self, seller_order_id: uuid.UUID) -> ParcelForShipping:
        parcel = await self.repo.seller_order_by_id(seller_order_id)
        if parcel is None:
            raise OrderNotFound
        return await self._parcel_for_shipping(parcel)

    async def set_tracking(
        self, seller_order_id: uuid.UUID, courier_name: str, tracking_code: str
    ) -> None:
        parcel = await self.repo.seller_order_by_id(seller_order_id)
        if parcel is not None:
            parcel.courier_name, parcel.tracking_code = courier_name, tracking_code
            await self.repo.flush()

    async def follow_courier(
        self, seller_order_id: uuid.UUID, courier_status: str, note: str | None = None
    ) -> list[str]:
        """Apply what the courier said. Returns the moves made (empty: nothing to do)."""
        found = await self.repo.seller_order_by_id(seller_order_id)
        if found is None:
            raise OrderNotFound
        order = await self.repo.get_by_id(found.order_id, lock=True)
        assert order is not None  # noqa: S101
        parcels = await self.repo.seller_orders([order.id])
        parcel = next(p for p in parcels if p.id == seller_order_id)
        steps = courier_steps(parcel.status, courier_status)
        if courier_status == "delivered" and parcel.status in (
            "delivery_failed",
            "returned_to_seller",
        ):
            logger.warning(
                "courier said delivered after the delivery failed: ignored",
                extra={"parcel": parcel.number, "parcel_status": parcel.status, "note": note},
            )
        for status in steps:
            await self._apply(
                order,
                parcels,
                [parcel],
                status,
                "courier",
                None,
                note,
                notify=status == steps[-1],
            )
        return steps

    # ------------------------------------------------------------------ online payments
    @staticmethod
    def _payment_facts(order: Order) -> OrderPaymentFacts:
        return OrderPaymentFacts(
            id=order.id,
            number=order.number,
            user_id=order.user_id,
            status=order.status,
            payment_method=order.payment_method,
            payment_status=order.payment_status,
            total_poisha=order.total_poisha,
            pay_by=order.pay_by,
            phone=order.ship_phone,
        )

    async def payment_facts(self, order_id: uuid.UUID, *, lock: bool = False) -> OrderPaymentFacts:
        order = await self.repo.get_by_id(order_id, lock=lock)
        if order is None:
            raise OrderNotFound
        return self._payment_facts(order)

    async def own_payment_facts(
        self, user_id: uuid.UUID, number: str, *, lock: bool = False
    ) -> OrderPaymentFacts:
        """One of the person's own orders (404 otherwise)."""
        return self._payment_facts(await self._require(user_id, number, lock=lock))

    async def mark_paid_online(self, order_id: uuid.UUID) -> list[PaidParcel]:
        """The money arrived (the caller has checked it with the provider and locked the order).
        Returns the parcels the shops can now see."""
        order = await self.repo.get_by_id(order_id, lock=True)
        if order is None:
            raise OrderNotFound
        order.payment_status = "paid"
        await self.repo.flush()
        await self.invoices.update_totals(order.id, self._money_snapshot(order))
        parcels = [p for p in await self.repo.seller_orders([order.id]) if p.status != "cancelled"]
        await events.publish(
            ORDER_PAID,
            {
                "order_id": str(order.id),
                "number": order.number,
                "phone": order.ship_phone,
                "total_display": format_tk(order.total_poisha),
            },
        )
        return [PaidParcel(p.seller_id, p.number, self.cod_amount(p)) for p in parcels]

    async def cancel_unpaid(self, order_id: uuid.UUID, reason: str) -> bool:
        """Release everything an unpaid online order holds. False when there is nothing to do."""
        order = await self.repo.get_by_id(order_id, lock=True)
        if order is None or not awaiting_payment(order) or order.status == "cancelled":
            return False
        parcels = await self.repo.seller_orders([order.id])
        targets = [p for p in parcels if p.status != "cancelled"]
        await self._apply(
            order, parcels, targets, "cancelled", "system", None, reason, notify=False
        )
        return True

    async def unpaid_overdue_ids(self, now: datetime, limit: int = 100) -> list[uuid.UUID]:
        return await self.repo.unpaid_overdue(now, limit)

    async def order_numbers(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        return await self.repo.order_numbers(ids)

    # ------------------------------------------------------------------ money facts
    async def parcel_money(self, seller_order_id: uuid.UUID) -> ParcelMoney | None:
        parcel = await self.repo.seller_order_by_id(seller_order_id)
        if parcel is None:
            return None
        order = await self.repo.get_by_id(parcel.order_id)
        assert order is not None  # noqa: S101
        return self._money_of(parcel, order)

    async def parcels_money(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, ParcelMoney]:
        found = await self.repo.parcels_with_orders(ids)
        return {parcel.id: self._money_of(parcel, order) for parcel, order in found}

    @staticmethod
    def _money_of(parcel: SellerOrder, order: Order) -> ParcelMoney:
        return ParcelMoney(
            paid_online=prepaid(order),
            delivery_fee_poisha=parcel.delivery_fee_poisha,
            seller_order_id=parcel.id,
            order_id=parcel.order_id,
            seller_id=parcel.seller_id,
            number=parcel.number,
            status=parcel.status,
            item_total_poisha=parcel.subtotal_poisha,
            discount_poisha=parcel.discount_poisha,
            commission_poisha=parcel.commission_poisha,
            commission_bps=parcel.commission_bps,
            cash_collected_poisha=parcel.cash_collected_poisha,
            delivered_at=parcel.cash_collected_at if parcel.status == "delivered" else None,
        )

    async def delivered_parcel_ids(self, since: datetime) -> list[uuid.UUID]:
        return await self.repo.delivered_ids(since)

    async def parcel_numbers(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        return await self.repo.parcel_numbers(ids)

    async def _paid_by_item(self, parcel: SellerOrder) -> dict[uuid.UUID, int]:
        """What the customer paid for each item: its line total less its share of the voucher."""
        items = await self.repo.items([parcel.id])
        totals = {i.id: i.line_total_poisha for i in items}
        discounts = split_discount(parcel.discount_poisha, totals)
        return {key: totals[key] - discounts[key] for key in totals}

    async def refund_item(self, seller_order_number: str, item_id: uuid.UUID) -> RefundItem:
        """Locks the order until the transaction ends."""
        found = await self.repo.seller_order_by_number(seller_order_number.strip().upper())
        if found is None:
            raise OrderNotFound
        await self.repo.get_by_id(found.order_id, lock=True)
        parcel = await self.repo.seller_order_by_id(found.id)
        item = await self.repo.item(item_id)
        if parcel is None or item is None or item.seller_order_id != parcel.id:
            raise OrderNotFound
        paid = await self._paid_by_item(parcel)
        return RefundItem(
            order_id=parcel.order_id,
            seller_order_id=parcel.id,
            status=parcel.status,
            order_item_id=item.id,
            qty=item.qty,
            paid_poisha=paid[item.id],
        )

    async def item_variants(self, item_ids: list[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
        return {item.id: item.variant_id for item, _, _ in await self.repo.item_labels(item_ids)}

    async def item_labels(self, item_ids: list[uuid.UUID]) -> dict[uuid.UUID, ItemLabel]:
        return {
            item.id: ItemLabel(
                order_number=order.number,
                seller_order_number=parcel.number,
                seller_id=parcel.seller_id,
                name=f"{item.product_name} ({item.variant_name})",
                paid_online=prepaid(order),
                customer_name=order.ship_name,
            )
            for item, parcel, order in await self.repo.item_labels(item_ids)
        }

    async def delivered_items(
        self,
        user_id: uuid.UUID,
        *,
        seller_order_number: str | None = None,
        product_id: uuid.UUID | None = None,
        lock: bool = False,
    ) -> list[DeliveredItem]:
        """The person's delivered items. lock=True also locks the orders until the commit."""
        rows = await self.repo.delivered_items(
            user_id,
            seller_order_number=seller_order_number.strip().upper()
            if seller_order_number
            else None,
            product_id=product_id,
        )
        if lock:
            for order_id in sorted({o.id for _, _, o in rows}, key=str):
                await self.repo.get_by_id(order_id, lock=True)
        paid: dict[uuid.UUID, int] = {}
        for parcel in {p.id: p for _, p, _ in rows}.values():
            paid.update(await self._paid_by_item(parcel))
        return [
            DeliveredItem(
                order_item_id=item.id,
                order_id=order.id,
                order_number=order.number,
                seller_order_id=parcel.id,
                seller_order_number=parcel.number,
                seller_id=parcel.seller_id,
                product_id=item.product_id,
                variant_id=item.variant_id,
                product_name=item.product_name,
                product_slug=item.product_slug,
                variant_name=item.variant_name,
                image_url=public_url(item.image_key),
                qty=item.qty,
                paid_poisha=paid[item.id],
                return_days=item.return_days,
                needs_prescription=item.needs_prescription,
                delivered_at=parcel.cash_collected_at or parcel.updated_at,
            )
            for item, parcel, order in rows
        ]

    # ------------------------------------------------------------------ admin and reports
    async def admin_list(
        self, status: str | None, search: str | None, cursor: str | None, limit: int
    ) -> CursorPage[AdminOrderRow]:
        """Search by order or parcel number, or by (part of) the delivery phone."""
        number = phone = None
        if search and search.strip():
            text = search.strip()
            digits = re.sub(r"[\s\-()+]", "", text)
            if digits.isdigit() and len(digits) >= 5:
                phone = digits[-10:]
            else:
                number = text.upper()
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.admin_page(status, number, phone, after, limit + 1)
        page = rows[:limit]
        parcels = await self.repo.seller_orders([o.id for o in page])
        more = len(rows) > limit
        return CursorPage(
            items=[
                AdminOrderRow(
                    number=o.number,
                    status=o.status,
                    payment_status=o.payment_status,
                    customer_name=o.ship_name,
                    customer_phone=o.ship_phone,
                    total_poisha=o.total_poisha,
                    total_display=format_tk(o.total_poisha),
                    parcel_count=sum(1 for p in parcels if p.order_id == o.id),
                    placed_at=o.placed_at,
                )
                for o in page
            ],
            next_cursor=encode_keyset(page[-1].placed_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    async def admin_get(self, number: str) -> AdminOrderDetail:
        order = await self.repo.get_by_number(number.strip().upper())
        if order is None:
            raise OrderNotFound
        parcels = await self.repo.seller_orders([order.id])
        items = await self.repo.items([p.id for p in parcels])
        shops = await self.sellers.get_summaries([p.seller_id for p in parcels])
        out = []
        for parcel in parcels:
            paid = await self._paid_by_item(parcel)
            amount = self.due_amount(order, parcel)
            out.append(
                AdminParcel(
                    number=parcel.number,
                    seller_id=parcel.seller_id,
                    shop_name=shops[parcel.seller_id].name if parcel.seller_id in shops else "",
                    status=parcel.status,
                    next_statuses=sorted(MOVES[parcel.status] - {"cancelled"}),
                    can_cancel=parcel.status in CANCELLABLE,
                    cod_amount_poisha=amount,
                    cod_amount_display=format_tk(amount),
                    commission_poisha=parcel.commission_poisha,
                    cash_collected_poisha=parcel.cash_collected_poisha,
                    cash_collected_at=parcel.cash_collected_at,
                    courier_name=parcel.courier_name,
                    tracking_code=parcel.tracking_code,
                    items=[
                        AdminItem(
                            id=i.id,
                            name=i.product_name,
                            variant_name=i.variant_name,
                            qty=i.qty,
                            line_total_poisha=i.line_total_poisha,
                            paid_poisha=paid[i.id],
                        )
                        for i in items
                        if i.seller_order_id == parcel.id
                    ],
                )
            )
        return AdminOrderDetail(
            customer_id=order.user_id, order=await self._detail(order), parcels=out
        )

    async def admin_cancel(
        self,
        number: str,
        reason: str,
        seller_order_number: str | None,
        staff: Staff,
    ) -> AdminOrderDetail:
        order = await self.repo.get_by_number(number.strip().upper())
        if order is None:
            raise OrderNotFound
        before = {"status": order.status, "total_poisha": order.total_poisha}
        await self.cancel(
            order.user_id,
            order.number,
            reason,
            seller_order_number,
            actor_type="admin",
            actor_id=staff.user_id,
        )
        await self.admin.record_audit(
            action="order.cancel",
            entity_type="order",
            entity_id=str(order.id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before=before,
            after={
                "status": order.status,
                "total_poisha": order.total_poisha,
                "reason": reason,
                "parcel": seller_order_number,
            },
            ip=staff.ip,
        )
        return await self.admin_get(order.number)

    async def sales_report(self, since: datetime, until: datetime) -> SalesReport:
        count, gmv, parcels, sellers, variants = await self.repo.report(since, until)
        return SalesReport(
            orders=count,
            gmv_poisha=gmv,
            parcels=parcels,
            sales_by_seller=sellers,
            sales_by_variant=variants,
        )

    async def export_orders(
        self, since: datetime, until: datetime, limit: int
    ) -> list[list[object]]:
        return [
            [
                o.number,
                _local(o.placed_at).strftime("%Y-%m-%d %H:%M"),
                o.status,
                o.payment_status,
                o.ship_district,
                o.subtotal_poisha,
                o.discount_poisha,
                o.delivery_fee_poisha,
                o.total_poisha,
            ]
            for o in await self.repo.placed_between(since, until, limit)
        ]

    # ------------------------------------------------------------------ shop numbers
    async def refresh_shop_stats(self, refunded: set[uuid.UUID]) -> int:
        """Work out each shop's delivery numbers from the last 180 days of real orders.

        ships in 48 h: of the parcels that left or are already 48 h old, those handed to the
        courier within 48 h. return rate: of the parcels delivered or come back, those that came
        back or were refunded (`refunded`: parcels with a paid refund)."""
        now = datetime.now(UTC)
        limit = timedelta(hours=48)
        totals: dict[uuid.UUID, list[int]] = {}  # parcels, due, in time, finished, returned
        for parcel, seller, status, placed, handed in await self.repo.parcel_history(
            now - timedelta(days=180)
        ):
            row = totals.setdefault(seller, [0, 0, 0, 0, 0])
            row[0] += 1
            if handed is not None or now - placed > limit:
                row[1] += 1
                row[2] += int(handed is not None and handed - placed <= limit)
            if status in ("delivered", "returned_to_seller"):
                row[3] += 1
                row[4] += int(status == "returned_to_seller" or parcel in refunded)
        return await self.sellers.set_stats(
            {
                seller: ShopStats(
                    orders_count=parcels,
                    ships_in_48h_pct=round(in_time * 100 / due) if due else 0,
                    return_rate_pct=round(returned * 100 / finished) if finished else 0,
                )
                for seller, (parcels, due, in_time, finished, returned) in totals.items()
            }
        )

    # ------------------------------------------------------------------ dashboard
    async def open_earnings(self, seller_id: uuid.UUID) -> tuple[int, int]:
        """(parcels not yet delivered, what the shop gets from them after commission)."""
        return await self.repo.seller_open_earnings(seller_id)

    async def seller_stats(self, context: SellerContext) -> SellerStats:
        now = _local(datetime.now(UTC))
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        money = context.is_owner or context.permissions.money

        async def figures(since: datetime) -> SalesFigures:
            count, total = await self.repo.seller_sales(context.seller_id, since)
            average = total // count if count else 0
            return SalesFigures(
                orders=count,
                sales_poisha=total if money else None,
                sales_display=format_tk(total) if money else None,
                average_order_poisha=average if money else None,
                average_order_display=format_tk(average) if money else None,
            )

        zone = get_settings().TIMEZONE
        first = today - timedelta(days=6)
        by_day = await self.repo.seller_sales_by_day(context.seller_id, first, zone)
        week = []
        for offset in range(7):
            day = (first + timedelta(days=offset)).date()
            count, total = by_day.get(day, (0, 0))
            week.append(
                DayFigures(
                    day=day,
                    orders=count,
                    sales_poisha=total if money else None,
                    sales_display=format_tk(total) if money else None,
                )
            )
        return SellerStats(
            today=await figures(today),
            last_30_days=await figures(today - timedelta(days=29)),
            last_7_days=week,
            pending_to_confirm=await self.repo.seller_count(context.seller_id, "pending"),
            low_stock_count=await self.catalog.low_stock_count(context.seller_id),
        )
