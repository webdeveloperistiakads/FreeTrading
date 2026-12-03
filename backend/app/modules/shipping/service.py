"""Business rules for shipping; the only place other modules may call.

Phase: 1 (delivery fees), 5 (courier bookings, labels, tracking)

ShippingService    the delivery zones and their fees
ShipmentsService   booking couriers, labels and following parcels

Booking never talks to a courier inside a web request. The request saves a "booking" row and
publishes an event; a task then claims it (booking -> sending), calls the courier with no database
transaction open, and records the answer. A parcel moves to "handed to courier" only when the
courier says it picked it up.

The orders and catalog services are only named in type hints here: catalog imports the delivery
fee rules from this file, so importing them for real would make a circle.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from app.core import events
from app.core.barcode import barcode_bars
from app.core.config import get_settings
from app.core.db_limits import outside_wait
from app.core.money import format_tk
from app.integrations.couriers import CourierError, get_courier
from app.integrations.couriers.base import Booking, CourierUpdate, Place, ShipmentRequest
from app.integrations.couriers.tracking import tracking_url
from app.integrations.pdf import get_pdf_renderer
from app.integrations.storage import get_storage
from app.modules.sellers.schemas import SellerContext
from app.modules.sellers.service import (
    SellerAccountsService,
    SellersService,
    require_permission,
)
from app.modules.shipping.exceptions import (
    AlreadyBooked,
    LabelUnavailable,
    NotReadyToBook,
    PackingSlipUnavailable,
    PickupAddressMissing,
    ShipmentNotFound,
    UnknownDeliveryZone,
)
from app.modules.shipping.labels import label_html, packing_slip_html
from app.modules.shipping.models import OPEN_STATUSES, Shipment, ShipmentEvent
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.schemas import (
    COURIER_LABELS,
    BookingCost,
    LabelLinkOut,
    ShipmentOut,
)

if TYPE_CHECKING:
    from app.modules.catalog.service import CatalogService
    from app.modules.orders.service import OrdersService

logger = logging.getLogger("freya.shipping")

STUCK_AFTER = timedelta(minutes=15)
INSIDE_DHAKA = "inside_dhaka"
OUTSIDE_DHAKA = "outside_dhaka"


class ShippingService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: ShippingRepository) -> None:
        self.repo = repo

    async def sync_default_zones(self) -> dict[str, int]:
        """Create or update the two delivery zones with the fees from settings."""
        settings = get_settings()
        wanted = {
            INSIDE_DHAKA: ("Inside Dhaka", settings.INSIDE_DHAKA_FEE_POISHA),
            OUTSIDE_DHAKA: ("Outside Dhaka", settings.OUTSIDE_DHAKA_FEE_POISHA),
        }
        for key, (name, fee) in wanted.items():
            await self.repo.upsert_zone(key, name, fee)
        return {key: fee for key, (_, fee) in wanted.items()}

    async def fee_poisha(self, zone_key: str) -> int:
        zone = await self.repo.get_zone(zone_key)
        if zone is None or not zone.is_active:
            raise UnknownDeliveryZone(zone_key)
        return zone.fee_poisha

    async def order_delivery_fee(self, zone_key: str, seller_ids: list[uuid.UUID]) -> int:
        """The delivery fee of one order. Today: one flat fee per order, by zone. seller_ids is
        here so the rule can become "per shop" later without changing checkout."""
        if not seller_ids:
            return 0
        try:
            return await self.fee_poisha(zone_key)
        except UnknownDeliveryZone:
            settings = get_settings()
            fallback = {
                INSIDE_DHAKA: settings.INSIDE_DHAKA_FEE_POISHA,
                OUTSIDE_DHAKA: settings.OUTSIDE_DHAKA_FEE_POISHA,
            }
            if zone_key not in fallback or await self.repo.get_zone(zone_key) is not None:
                raise
            return fallback[zone_key]

    async def preview_fees(self) -> tuple[int, int]:
        """(inside Dhaka, outside Dhaka) as the website shows them before an address is chosen.
        The same numbers checkout charges."""
        settings = get_settings()
        fees = []
        for key, fallback in (
            (INSIDE_DHAKA, settings.INSIDE_DHAKA_FEE_POISHA),
            (OUTSIDE_DHAKA, settings.OUTSIDE_DHAKA_FEE_POISHA),
        ):
            zone = await self.repo.get_zone(key)
            fees.append(zone.fee_poisha if zone and zone.is_active else fallback)
        return fees[0], fees[1]

    async def zone_key_for(self, inside_dhaka: bool) -> str:
        return INSIDE_DHAKA if inside_dhaka else OUTSIDE_DHAKA

    async def booking_cost(self, seller_order_id: uuid.UUID) -> BookingCost | None:
        """Who carried a parcel and what it cost. None when no courier was ever booked."""
        row = await self.repo.for_parcel(seller_order_id)
        if row is None or row.status == "cancelled" or not row.tracking_code:
            return None
        return BookingCost(courier=row.courier, delivery_charge_poisha=row.delivery_charge_poisha)


SHIPMENT_REQUESTED = "shipment_requested"
STALE_AFTER = timedelta(hours=6)
DEFAULT_ITEM_GRAMS = 500
# Further along means a later message cannot take the shipment back.
_RANK = {
    "booked": 1,
    "picked": 2,
    "in_transit": 3,
    "out_for_delivery": 4,
    "failed": 5,
    "delivered": 6,
    "returned": 6,
}


class ShipmentsService:
    def __init__(
        self,
        repo: ShippingRepository,
        orders: "OrdersService",
        sellers: SellersService,
        catalog: "CatalogService",
        accounts: SellerAccountsService,
    ) -> None:
        self.repo = repo
        self.orders = orders
        self.sellers = sellers
        self.catalog = catalog
        self.accounts = accounts

    @staticmethod
    def _out(row: Shipment) -> ShipmentOut:
        return ShipmentOut(
            courier=row.courier,
            status=row.status,
            consignment_id=row.consignment_id,
            tracking_code=row.tracking_code,
            cod_amount_poisha=row.cod_amount_poisha,
            cod_amount_display=format_tk(row.cod_amount_poisha),
            delivery_charge_poisha=row.delivery_charge_poisha,
            weight_grams=row.weight_grams,
            error=row.error,
            booked_at=row.booked_at,
            picked_at=row.picked_at,
            delivered_at=row.delivered_at,
            has_label=row.tracking_code is not None,
            tracking_url=tracking_url(row.courier, row.tracking_code),
        )

    async def summary(self, seller_id: uuid.UUID, number: str) -> ShipmentOut | None:
        parcel = await self.orders.parcel_of_seller(seller_id, number)
        row = await self.repo.for_parcel(parcel.seller_order_id)
        return None if row is None else self._out(row)

    # ------------------------------------------------------------------ booking
    async def book(
        self,
        context: SellerContext,
        number: str,
        courier: str,
        weight_grams: int | None = None,
        note: str | None = None,
    ) -> ShipmentOut:
        require_permission(context, "orders")
        parcel = await self.orders.parcel_of_seller(context.seller_id, number, lock=True)
        if parcel.status != "packed":
            raise NotReadyToBook(parcel.status)
        if await self.sellers.pickup_point(context.seller_id) is None:
            raise PickupAddressMissing
        row = await self.repo.for_parcel(parcel.seller_order_id, lock=True)
        if row is not None and row.status not in ("booking_failed", "cancelled"):
            raise AlreadyBooked
        if weight_grams is None:
            variants = await self.catalog.variant_weights([v for v, _ in parcel.variant_quantities])
            weight_grams = sum(
                (variants.get(v) or DEFAULT_ITEM_GRAMS) * qty
                for v, qty in parcel.variant_quantities
            )
        if row is None:
            row = Shipment(
                seller_order_id=parcel.seller_order_id,
                courier=courier,
                cod_amount_poisha=parcel.cod_amount_poisha,
                weight_grams=weight_grams,
            )
        row.courier, row.weight_grams, row.note = courier, weight_grams, note or None
        row.cod_amount_poisha = parcel.cod_amount_poisha
        row.status, row.error = "booking", None
        row.consignment_id = row.tracking_code = row.label_key = None
        row.booked_at = row.picked_at = row.delivered_at = None
        row.delivery_charge_poisha = 0
        row.last_update_at = datetime.now(UTC)
        await self.repo.add(row)
        if courier == "manual":  # the shop's own delivery: there is nobody to call
            code = f"MAN-{uuid.uuid4().hex[:10].upper()}"
            await self._record_booking(row, parcel.seller_order_id, Booking(code, code, 0))
        else:
            await events.publish(SHIPMENT_REQUESTED, {"shipment_id": str(row.id)})
        return self._out(row)

    async def claim_booking(self, shipment_id: uuid.UUID) -> ShipmentRequest | None:
        """The task takes the booking. None when somebody else has it, or it was withdrawn."""
        row = await self.repo.get(shipment_id, lock=True)
        if row is None or row.status != "booking":
            return None
        parcel = await self.orders.parcel_for_shipping(row.seller_order_id)
        pickup = await self.sellers.pickup_point(parcel.seller_id)
        if parcel.status != "packed" or pickup is None:
            row.status = "cancelled" if parcel.status == "cancelled" else "booking_failed"
            row.error = "The parcel is no longer ready to book."
            await self.repo.flush()
            return None
        row.status = "sending"
        await self.repo.flush()
        return ShipmentRequest(
            reference=parcel.number,
            recipient_name=parcel.recipient_name,
            recipient_phone=parcel.recipient_phone,
            destination=Place(parcel.district, parcel.area, parcel.upazila, parcel.address),
            cod_amount_poisha=parcel.cod_amount_poisha,
            weight_grams=row.weight_grams,
            quantity=parcel.quantity,
            description=parcel.description,
            note=row.note,
            pickup_name=pickup.name,
            pickup_phone=pickup.phone,
            pickup=Place(pickup.district, pickup.area, None, pickup.address),
        )

    async def courier_of(self, shipment_id: uuid.UUID) -> str:
        row = await self.repo.get(shipment_id)
        if row is None:
            raise ShipmentNotFound
        return row.courier

    async def record_booking(self, shipment_id: uuid.UUID, booking: Booking) -> None:
        row = await self.repo.get(shipment_id, lock=True)
        if row is None:
            raise ShipmentNotFound
        parcel = await self.orders.parcel_for_shipping(row.seller_order_id)
        await self._record_booking(row, parcel.seller_order_id, booking)
        if parcel.status == "cancelled":  # cancelled while we were talking to the courier
            await self.cancel_for_parcel(parcel.seller_order_id)

    async def _record_booking(
        self, row: Shipment, seller_order_id: uuid.UUID, booking: Booking
    ) -> None:
        row.consignment_id, row.tracking_code = booking.consignment_id, booking.tracking_code
        row.delivery_charge_poisha = booking.delivery_charge_poisha
        row.status, row.error = "booked", None
        row.booked_at = row.last_update_at = datetime.now(UTC)
        await self.repo.flush()
        await self.orders.set_tracking(
            seller_order_id, COURIER_LABELS[row.courier], booking.tracking_code
        )

    async def record_booking_failure(self, shipment_id: uuid.UUID, message: str) -> None:
        row = await self.repo.get(shipment_id, lock=True)
        if row is not None and row.status in ("booking", "sending"):
            await self._fail_booking(row, message)

    async def fail_stuck_bookings(self) -> int:
        """A booking with no answer after 15 minutes is shown as failed. It is never sent again by
        itself: the shop checks with the courier and presses Retry booking."""
        rows = await self.repo.stuck_bookings(datetime.now(UTC) - STUCK_AFTER, 100)
        for row in rows:
            await self._fail_booking(row, "The courier did not answer in time.")
        return len(rows)

    async def _fail_booking(self, row: Shipment, message: str) -> None:
        row.status, row.error = "booking_failed", message[:500]
        row.last_update_at = datetime.now(UTC)
        await self.repo.flush()
        parcel = await self.orders.parcel_for_shipping(row.seller_order_id)
        link = get_settings().site_link(f"/seller/orders/{parcel.number}")
        await self.accounts.notify_in_app(
            parcel.seller_id,
            "seller_booking_failed",
            f"Courier booking failed for order {parcel.number} "
            f"({COURIER_LABELS[row.courier]}): {message[:200]} Check with the courier that it "
            f"was not booked, then press Retry booking: {link}",
        )

    async def cancel_for_parcel(self, seller_order_id: uuid.UUID) -> bool:
        """The parcel was cancelled: withdraw the booking if the courier does not have it yet."""
        row = await self.repo.for_parcel(seller_order_id, lock=True)
        if row is None or row.status not in ("booking", "booked", "booking_failed"):
            return False
        if row.status == "booked" and row.courier != "manual":
            await outside_wait(self.repo.session)
            try:
                await get_courier(row.courier).cancel(
                    row.consignment_id or "", row.tracking_code or ""
                )
            except CourierError as exc:
                row.error = str(exc)[:500]  # a person must cancel it with the courier
        row.status = "cancelled"
        await self.repo.flush()
        return True

    # ------------------------------------------------------------------ packing slip
    async def packing_slip(self, context: SellerContext, number: str) -> tuple[str, bytes]:
        """(file name, PDF) of one of the shop's own orders, booked with a courier or not."""
        order = await self.orders.seller_get(context, number)  # permission, 404 for others
        shipment = await self.summary(context.seller_id, order.number)
        shop = (await self.sellers.contacts([context.seller_id]))[context.seller_id].shop_name
        html = packing_slip_html(shop, order, shipment)
        await outside_wait(self.repo.session)  # the PDF engine
        try:
            pdf = await get_pdf_renderer().render(html)
        except Exception as exc:
            logger.exception("a packing slip could not be rendered")
            raise PackingSlipUnavailable from exc
        return f"Freya-Packing-slip-{order.number}.pdf", pdf

    # ------------------------------------------------------------------ label
    async def label_link(self, context: SellerContext, number: str) -> LabelLinkOut:
        require_permission(context, "orders")
        parcel = await self.orders.parcel_of_seller(context.seller_id, number)
        row = await self.repo.for_parcel(parcel.seller_order_id, lock=True)
        # the booking of a cancelled parcel is withdrawn by a task: the parcel is what counts
        if (
            row is None
            or not row.tracking_code
            or row.status == "cancelled"
            or parcel.status == "cancelled"
        ):
            raise LabelUnavailable
        storage = get_storage()
        await outside_wait(self.repo.session)  # the courier, the PDF engine and storage
        if not row.label_key or await storage.size(row.label_key) is None:
            row.label_key = await self._make_label(row, parcel.number)
            await self.repo.flush()
        seconds = get_settings().SIGNED_URL_SECONDS
        url = await storage.presign_get(row.label_key, seconds, f"Freya-Label-{parcel.number}.pdf")
        return LabelLinkOut(url=url, expires_in_seconds=seconds)

    async def _make_label(self, row: Shipment, number: str) -> str:
        """The courier's own label, or the Freya label when it has none."""
        tracking = row.tracking_code or ""
        try:
            pdf = None
            if row.courier != "manual":
                pdf = await get_courier(row.courier).label(tracking)
            if pdf is None:
                parcel = await self.orders.parcel_for_shipping(row.seller_order_id)
                pickup = await self.sellers.pickup_point(parcel.seller_id)
                bars, width = barcode_bars(tracking)
                pdf = await get_pdf_renderer().render(
                    label_html(row.courier, tracking, parcel, pickup, row, bars, width)
                )
        except Exception as exc:
            raise LabelUnavailable("We could not make the label just now. Try again.") from exc
        key = f"private/labels/{number}-{uuid.uuid4().hex}.pdf"
        await get_storage().put(key, pdf, "application/pdf")
        return key

    # ------------------------------------------------------------------ tracking
    async def apply_update(self, courier: str, update: CourierUpdate) -> list[str]:
        """Save what the courier said and move the order with it. Returns the order moves made."""
        row = await self.repo.find(courier, update.consignment_id, update.tracking_code)
        if row is None:
            raise ShipmentNotFound
        now = datetime.now(UTC)
        await self.repo.add(
            ShipmentEvent(
                shipment_id=row.id,
                status=update.status or "other",
                raw={"provider_status": update.provider_status, "body": update.raw},
                occurred_at=update.occurred_at or now,
            )
        )
        row.last_update_at = now
        status = update.status
        if status and row.status in OPEN_STATUSES and _RANK[status] >= _RANK[row.status]:
            row.status = status
            if status != "failed" and row.picked_at is None:
                row.picked_at = update.occurred_at or now
            if status == "delivered":
                row.delivered_at = update.occurred_at or now
        await self.repo.flush()
        if status is None or row.status == "cancelled":
            return []
        return await self.orders.follow_courier(
            row.seller_order_id,
            status,
            f"{COURIER_LABELS[courier]}: {update.provider_status}"[:300],
        )

    async def stale_shipments(self, limit: int = 100) -> list[tuple[str, str, str]]:
        """(courier, consignment id, tracking code) of parcels with no news for 6 hours."""
        rows = await self.repo.stale(datetime.now(UTC) - STALE_AFTER, limit)
        return [(r.courier, r.consignment_id or "", r.tracking_code or "") for r in rows]
