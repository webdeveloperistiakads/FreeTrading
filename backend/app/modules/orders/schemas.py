"""Pydantic request and response models for orders.

Phase: 4

Money is integer poisha (`*_poisha`) with a ready to show text next to it (`*_display`).
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.payments.schemas import PaymentOut
from app.modules.shipping.schemas import ShipmentOut

SellerOrderStatus = Literal[
    "pending",
    "confirmed",
    "packed",
    "handed_to_courier",
    "out_for_delivery",
    "delivered",
    "cancelled",
    "delivery_failed",
    "returned_to_seller",
]
OrderStatus = Literal[
    "pending",
    "confirmed",
    "processing",
    "shipped",
    "out_for_delivery",
    "partially_delivered",
    "delivered",
    "delivery_failed",
    "returned",
    "cancelled",
]
DeliveryZone = Literal["inside_dhaka", "outside_dhaka"]


# --------------------------------------------------------------------------- what checkout hands over
@dataclass(frozen=True)
class NewOrderItem:
    product_id: uuid.UUID
    variant_id: uuid.UUID
    seller_id: uuid.UUID
    product_name: str
    product_slug: str
    variant_name: str
    sku: str
    image_key: str | None
    unit_price_poisha: int
    list_price_poisha: int
    qty: int
    return_days: int
    needs_prescription: bool
    prescription_id: uuid.UUID | None = None
    flash_sale_item_id: uuid.UUID | None = None


@dataclass(frozen=True)
class ShippingSnapshot:
    name: str
    phone: str
    division: str
    district: str
    upazila: str | None
    area: str
    line: str


@dataclass(frozen=True)
class NewOrder:
    id: uuid.UUID
    user_id: uuid.UUID
    address: ShippingSnapshot
    delivery_zone: str
    delivery_fee_poisha: int
    items: list[NewOrderItem]
    coupon_id: uuid.UUID | None
    discount_by_seller: dict[uuid.UUID, int]
    note: str | None
    payment_method: str = "cod"


@dataclass(frozen=True)
class PlacedOrder:
    id: uuid.UUID
    number: str
    status: str
    total_poisha: int
    subtotal_poisha: int
    delivery_fee_poisha: int
    discount_poisha: int
    seller_order_numbers: list[str]
    seller_ids: list[uuid.UUID]
    # Cash to collect for each parcel, in the same order as the numbers.
    seller_order_amounts: list[int]


@dataclass(frozen=True)
class OrderPaymentFacts:
    """What the payments module needs to know about an order."""

    id: uuid.UUID
    number: str
    user_id: uuid.UUID
    status: str
    payment_method: str
    payment_status: str
    total_poisha: int
    pay_by: datetime | None
    phone: str


@dataclass(frozen=True)
class PaidParcel:
    seller_id: uuid.UUID
    number: str
    amount_poisha: int


# --------------------------------------------------------------------------- answers
class TimelineEvent(BaseModel):
    status: SellerOrderStatus
    label: str
    at: datetime
    note: str | None = None


class OrderItemOut(BaseModel):
    product_id: uuid.UUID
    variant_id: uuid.UUID
    product_slug: str
    product_name: str
    variant_name: str
    sku: str
    image_url: str | None
    qty: int
    unit_price_poisha: int
    unit_price_display: str
    list_price_poisha: int
    line_total_poisha: int
    line_total_display: str
    return_days: int
    needs_prescription: bool


class SellerOrderOut(BaseModel):
    number: str
    status: SellerOrderStatus
    status_label: str
    seller_id: uuid.UUID
    seller_slug: str
    seller_name: str
    subtotal_poisha: int
    subtotal_display: str
    delivery_fee_poisha: int
    discount_poisha: int
    can_cancel: bool
    cancelled_reason: str | None
    # Shown once the parcel is with the courier.
    courier_name: str | None
    tracking_code: str | None
    items: list[OrderItemOut]
    timeline: list[TimelineEvent]


class AddressSnapshotOut(BaseModel):
    name: str
    phone: str
    division: str
    district: str
    upazila: str | None
    area: str
    line: str


class OrderDetail(BaseModel):
    number: str
    status: OrderStatus
    status_label: str
    placed_at: datetime
    estimated_delivery: date
    delivery_zone: DeliveryZone
    address: AddressSnapshotOut
    note: str | None
    subtotal_poisha: int
    subtotal_display: str
    delivery_fee_poisha: int
    delivery_fee_display: str
    discount_poisha: int
    discount_display: str
    total_poisha: int
    total_display: str
    payment: PaymentOut | None
    invoice_number: str | None
    # VAT inside the total, when the invoice shows it (basis points)
    invoice_vat_rate_bps: int | None = None
    can_cancel: bool
    seller_orders: list[SellerOrderOut]
    # an online order whose money has not arrived yet, and until when it can be paid
    awaiting_payment: bool = False
    can_pay: bool = False
    pay_by: datetime | None = None


class OrderSummary(BaseModel):
    number: str
    status: OrderStatus
    status_label: str
    placed_at: datetime
    total_poisha: int
    total_display: str
    item_count: int
    parcel_count: int
    first_item_name: str
    first_item_image_url: str | None
    invoice_number: str | None
    awaiting_payment: bool = False


class CancelIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
    # Cancel one parcel only. Without it every parcel of the order is cancelled.
    seller_order_number: str | None = Field(default=None, max_length=28)


class InvoiceLinkOut(BaseModel):
    invoice_number: str
    url: str
    expires_in_seconds: int


class TrackIn(BaseModel):
    order_number: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=28)
    ]
    phone: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=20)]


class TrackShipment(BaseModel):
    number: str
    status: SellerOrderStatus
    status_label: str
    item_count: int
    courier_name: str | None
    tracking_code: str | None
    timeline: list[TimelineEvent]


class TrackOut(BaseModel):
    """Public: no name, no address, no prices."""

    order_number: str
    status: OrderStatus
    status_label: str
    estimated_delivery: date
    delivery_zone: DeliveryZone
    shipments: list[TrackShipment]


class MoveStatusIn(BaseModel):
    status: SellerOrderStatus
    note: str | None = Field(default=None, max_length=300)
    courier_name: str | None = Field(default=None, max_length=40)
    tracking_code: str | None = Field(default=None, max_length=80)


# --------------------------------------------------------------------------- the shop's side
SellerAction = Literal["confirm", "pack", "cancel", "book_courier"]


@dataclass(frozen=True)
class ParcelForShipping:
    """What booking a courier needs to know about one seller order."""

    seller_order_id: uuid.UUID
    seller_id: uuid.UUID
    number: str
    status: str
    cod_amount_poisha: int
    recipient_name: str
    recipient_phone: str
    address: str
    area: str
    upazila: str | None
    district: str
    description: str
    quantity: int
    variant_quantities: list[tuple[uuid.UUID, int]]


class SellerOrderSummary(BaseModel):
    number: str
    status: SellerOrderStatus
    status_label: str
    placed_at: datetime
    customer_name: str
    area: str
    district: str
    item_count: int
    first_item_name: str
    first_item_image_url: str | None
    cod_amount_poisha: int
    cod_amount_display: str
    # paid online: the rider collects nothing
    paid_online: bool = False
    # What the customer pays for this parcel (goods, discount and delivery), however they pay.
    total_poisha: int = 0
    total_display: str = ""
    # Different products in the parcel; item_count is the quantity of everything.
    item_lines: int = 1


class SellerOrderDetail(BaseModel):
    """One parcel as its shop sees it: never anything about other shops' parcels."""

    number: str
    status: SellerOrderStatus
    status_label: str
    placed_at: datetime
    address: AddressSnapshotOut
    note: str | None
    delivery_zone: DeliveryZone
    items: list[OrderItemOut]
    subtotal_poisha: int
    subtotal_display: str
    discount_poisha: int
    delivery_fee_poisha: int
    cod_amount_poisha: int
    cod_amount_display: str
    # None for staff without the money permission.
    commission_poisha: int | None
    earnings_poisha: int | None
    cancelled_reason: str | None
    # Set when this parcel was delivered (the amount is hidden without the money permission).
    cash_collected_poisha: int | None
    cash_collected_at: datetime | None
    courier_name: str | None
    tracking_code: str | None
    actions: list[SellerAction]
    timeline: list[TimelineEvent]
    shipment: ShipmentOut | None = None
    paid_online: bool = False


class SellerCancelIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class SalesFigures(BaseModel):
    orders: int
    # None for staff without the money permission.
    sales_poisha: int | None
    sales_display: str | None
    average_order_poisha: int | None
    average_order_display: str | None


class DayFigures(BaseModel):
    """One Dhaka day of the last seven (oldest first, today last): parcels placed that day, cancelled
    ones left out, and their goods value after discount."""

    day: date
    orders: int
    # None for staff without the money permission.
    sales_poisha: int | None
    sales_display: str | None


class SellerStats(BaseModel):
    today: SalesFigures
    last_30_days: SalesFigures
    last_7_days: list[DayFigures] = []
    pending_to_confirm: int
    low_stock_count: int


class ParcelMoney(BaseModel):
    """What the ledger and refunds need to know about one seller order."""

    seller_order_id: uuid.UUID
    order_id: uuid.UUID
    seller_id: uuid.UUID
    number: str
    status: str
    item_total_poisha: int
    discount_poisha: int
    commission_poisha: int
    commission_bps: int
    cash_collected_poisha: int | None
    delivered_at: datetime | None
    paid_online: bool = False
    delivery_fee_poisha: int = 0


class RefundItem(BaseModel):
    """One order item as a refund sees it."""

    order_id: uuid.UUID
    seller_order_id: uuid.UUID
    status: str
    order_item_id: uuid.UUID
    qty: int
    # What the customer paid for the goods of this item, after any voucher.
    paid_poisha: int


class ItemLabel(BaseModel):
    # Who the order was for (the name on its delivery address).
    customer_name: str = ""
    order_number: str
    seller_order_number: str
    seller_id: uuid.UUID
    name: str
    paid_online: bool = False


class AdminOrderRow(BaseModel):
    number: str
    status: OrderStatus
    payment_status: str
    customer_name: str
    customer_phone: str
    total_poisha: int
    total_display: str
    parcel_count: int
    placed_at: datetime


class AdminItem(BaseModel):
    id: uuid.UUID
    name: str
    variant_name: str
    qty: int
    line_total_poisha: int
    paid_poisha: int


class AdminParcel(BaseModel):
    number: str
    seller_id: uuid.UUID
    shop_name: str
    status: SellerOrderStatus
    # The moves an admin may make from here (cancel has its own action).
    next_statuses: list[SellerOrderStatus]
    can_cancel: bool
    cod_amount_poisha: int
    cod_amount_display: str
    commission_poisha: int
    cash_collected_poisha: int | None
    cash_collected_at: datetime | None
    courier_name: str | None
    tracking_code: str | None
    items: list[AdminItem]


class AdminOrderDetail(BaseModel):
    customer_id: uuid.UUID
    order: OrderDetail
    parcels: list[AdminParcel]


class AdminMoveIn(MoveStatusIn):
    # An admin moving a parcel always says why.
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class AdminCancelIn(CancelIn):
    pass


class SalesReport(BaseModel):
    """Raw figures of the orders placed in a period."""

    orders: int
    gmv_poisha: int
    parcels: dict[str, int]
    sales_by_seller: dict[uuid.UUID, int]
    sales_by_variant: dict[uuid.UUID, int]


class DeliveredItem(BaseModel):
    """One item of a delivered parcel, as returns and reviews see it."""

    order_item_id: uuid.UUID
    order_id: uuid.UUID
    order_number: str
    seller_order_id: uuid.UUID
    seller_order_number: str
    seller_id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID
    product_name: str
    product_slug: str
    variant_name: str
    image_url: str | None
    qty: int
    # What the customer paid for the goods, after any voucher.
    paid_poisha: int
    return_days: int
    needs_prescription: bool
    delivered_at: datetime
