"""Customer returns: asking, the shop's (then Freya's) decision, fetching the goods, receiving them.

Phase: 7

requested -> approved -> pickup_booked -> received -> refunded     (replacement: -> closed)
requested -> rejected

The shop decides within 48 hours; after that only an admin. Receiving puts the goods back in stock
and, for a refund, creates it through ReturnsService (the Phase 6 refund and ledger code).
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core import events
from app.core.company import get_company
from app.core.config import get_settings
from app.core.idempotency import with_idempotency_key
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.private_files import PICTURES, FileLink, accept_upload, signed_link, upload_link
from app.integrations.couriers.base import Booking, Place, ShipmentRequest
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.catalog.service import CatalogService
from app.modules.orders.schemas import DeliveredItem
from app.modules.orders.service import OrdersService
from app.modules.returns.exceptions import (
    ItemNotDelivered,
    NotReturnable,
    PhotosRequired,
    QtyNotAvailable,
    ReturnNotFound,
    SellerStillDeciding,
    SellerTimeOver,
    WindowClosed,
    WrongReturnState,
)
from app.modules.returns.models import ReturnItem, ReturnRequest
from app.modules.returns.repository import ReturnsRepository
from app.modules.returns.schemas import (
    PHOTO_MAX_BYTES,
    PhotoUploadIn,
    ReturnableItem,
    ReturnDetail,
    ReturnIn,
    ReturnLineOut,
    ReturnOut,
    ReturnSummary,
)
from app.modules.returns.service import RETURN_CHANGED, ReturnsService
from app.modules.sellers.schemas import SellerContext
from app.modules.sellers.service import SellerAccountsService, SellersService, require_permission
from app.modules.shipping.service import ShippingService

# Published when a courier should fetch the goods: {"return_id"}.
PICKUP_REQUESTED = "return_pickup_requested"
SELLER_HOURS = 48
FAULTS = ("damaged", "wrong_item", "not_as_described")
NEEDS_PHOTOS = ("damaged", "wrong_item")
DEFAULT_GRAMS = 500


def utcnow() -> datetime:
    """One clock for the module (tests freeze it)."""
    return datetime.now(UTC)


def local_day(moment: datetime) -> date:
    return moment.astimezone(ZoneInfo(get_settings().TIMEZONE)).date()


def window_days(reason: str, product_days: int) -> int:
    """Days after delivery in which a return may be asked. A fault: RETURN_WINDOW_DAYS. A change
    of mind or size: also never longer than the product promised."""
    setting = get_settings().RETURN_WINDOW_DAYS
    return setting if reason in FAULTS else min(setting, product_days)


class ReturnRequestsService:
    def __init__(
        self,
        repo: ReturnsRepository,
        refunds: ReturnsService,
        orders: OrdersService,
        catalog: CatalogService,
        sellers: SellersService,
        accounts: SellerAccountsService,
        shipping: ShippingService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.refunds = refunds
        self.orders = orders
        self.catalog = catalog
        self.sellers = sellers
        self.accounts = accounts
        self.shipping = shipping
        self.admin = admin

    # ------------------------------------------------------------------ the customer
    @staticmethod
    def _prefix(user_id: uuid.UUID) -> str:
        return f"private/returns/{user_id}/"

    async def upload_url(self, user_id: uuid.UUID, data: PhotoUploadIn) -> FileLink:
        return await upload_link(
            self._prefix(user_id), data.content_type, data.size_bytes, PHOTO_MAX_BYTES, PICTURES
        )

    async def returnable(self, user_id: uuid.UUID) -> list[ReturnableItem]:
        """Delivered items that can still be returned today."""
        items = await self.orders.delivered_items(user_id)
        medicine = await self.catalog.medicine_ids(list({i.product_id for i in items}))
        today = local_day(utcnow())
        out = []
        for item in items:
            delivered = local_day(item.delivered_at)
            is_medicine = item.product_id in medicine or item.needs_prescription

            def last(reason: str, i: DeliveredItem = item, d: date = delivered) -> date | None:
                days = window_days(reason, i.return_days)
                day = d + timedelta(days=days)
                return day if days > 0 and day >= today else None

            faults = last("damaged")
            mind = None if is_medicine else last("changed_mind")
            left = item.qty - await self.repo.units_taken(item.order_item_id)
            if left <= 0 or (faults is None and mind is None):
                continue
            out.append(
                ReturnableItem(
                    order_item_id=item.order_item_id,
                    seller_order_number=item.seller_order_number,
                    order_number=item.order_number,
                    name=item.product_name,
                    variant_name=item.variant_name,
                    image_url=item.image_url,
                    delivered_at=item.delivered_at,
                    qty=left,
                    last_day_for_faults=faults,
                    last_day_for_change_of_mind=mind,
                    is_medicine=is_medicine,
                )
            )
        return out

    async def create(self, user_id: uuid.UUID, data: ReturnIn, key: str) -> ReturnDetail:
        async def action() -> tuple[int, dict[str, Any]]:
            return 201, (await self._create(user_id, data)).model_dump(mode="json")

        _, body = await with_idempotency_key(
            self.repo.session,
            key=key,
            user_id=user_id,
            request_payload={"return": data.model_dump(mode="json")},
            action=action,
        )
        return ReturnDetail.model_validate(body)

    async def _create(self, user_id: uuid.UUID, data: ReturnIn) -> ReturnDetail:
        # locks the order: two requests for the same units cannot both pass
        items = {
            i.order_item_id: i
            for i in await self.orders.delivered_items(
                user_id, seller_order_number=data.seller_order_number, lock=True
            )
        }
        wanted = {line.order_item_id: line.qty for line in data.items}
        if not items or len(wanted) != len(data.items) or not set(wanted) <= set(items):
            raise ItemNotDelivered
        if data.reason in NEEDS_PHOTOS and not data.photo_keys:
            raise PhotosRequired
        medicine = await self.catalog.medicine_ids(list({i.product_id for i in items.values()}))
        today = local_day(utcnow())
        for item_id, qty in wanted.items():
            item = items[item_id]
            if data.reason != "damaged" and (
                item.product_id in medicine or item.needs_prescription
            ):
                raise NotReturnable("Medicine can only be returned if it arrived damaged.")
            days = window_days(data.reason, item.return_days)
            if days <= 0:
                raise NotReturnable
            # day 7 after delivery is the last day of a 7 day window
            if (today - local_day(item.delivered_at)).days > days:
                raise WindowClosed(days)
            left = item.qty - await self.repo.units_taken(item_id)
            if qty > left:
                raise QtyNotAvailable(max(0, left))
        photos = [
            await accept_upload(self._prefix(user_id), key, PHOTO_MAX_BYTES)
            for key in dict.fromkeys(data.photo_keys)
        ]
        first = next(iter(items.values()))
        request = ReturnRequest(
            id=uuid.uuid4(),
            number=f"FT-R-{await self.repo.next_number():06d}",
            order_id=first.order_id,
            seller_order_id=first.seller_order_id,
            seller_id=first.seller_id,
            user_id=user_id,
            status="requested",
            reason=data.reason,
            description=data.description.strip(),
            photo_keys=photos,
            resolution=data.resolution,
            refund_method=data.refund_method,
        )
        await self.repo.add_all([request])
        await self.repo.add_all(
            [
                ReturnItem(return_request_id=request.id, order_item_id=i, qty=q)
                for i, q in wanted.items()
            ]
        )
        await self.accounts.notify_shop(
            request.seller_id,
            "seller_return_requested",
            f"{get_company().name}: return {request.number} for order {first.seller_order_number}. Approve or "
            f"reject it within {SELLER_HOURS} hours: "
            f"{get_settings().site_link('/seller/returns')}",
        )
        await self._changed(request)
        return await self._detail(request)

    async def mine(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> CursorPage[ReturnOut]:
        return await self._page(cursor, limit, user_id=user_id)

    async def get_mine(self, user_id: uuid.UUID, number: str) -> ReturnDetail:
        request = await self._require(number)
        if request.user_id != user_id:
            raise ReturnNotFound
        return await self._detail(request)

    # ------------------------------------------------------------------ the shop
    async def seller_list(
        self, context: SellerContext, status: str | None, cursor: str | None, limit: int
    ) -> CursorPage[ReturnOut]:
        require_permission(context, "orders")
        return await self._page(cursor, limit, seller_id=context.seller_id, status=status)

    async def seller_summary(self, context: SellerContext) -> ReturnSummary:
        """Two numbers for the dashboard, counted by the database: no need to read every return."""
        require_permission(context, "orders")
        waiting, recent = await self.repo.shop_counts(
            context.seller_id, utcnow() - timedelta(days=30)
        )
        return ReturnSummary(waiting_for_decision=waiting, last_30_days=recent)

    async def _of_shop(
        self, context: SellerContext, number: str, *, lock: bool = False
    ) -> ReturnRequest:
        require_permission(context, "orders")
        request = await self._require(number, lock=lock)
        if request.seller_id != context.seller_id:
            raise ReturnNotFound
        return request

    async def seller_get(self, context: SellerContext, number: str) -> ReturnDetail:
        return await self._detail(await self._of_shop(context, number), seller=True)

    def _actor(self, context: SellerContext) -> Staff:
        return Staff(user_id=context.user.id, role="seller", ip=None)

    async def seller_decide(
        self, context: SellerContext, number: str, approve: bool, reason: str | None = None
    ) -> ReturnDetail:
        request = await self._of_shop(context, number, lock=True)
        self._waiting(request)
        if utcnow() > self._deadline(request):
            raise SellerTimeOver
        await self._decide(request, self._actor(context), approve, reason)
        return await self._detail(request, seller=True)

    async def seller_book_pickup(self, context: SellerContext, number: str) -> ReturnDetail:
        """Ask the courier again after a failed pickup booking."""
        request = await self._of_shop(context, number, lock=True)
        if request.status != "approved" or not request.pickup_error:
            raise WrongReturnState(request.status)
        request.pickup_error = None
        await self.repo.flush()
        await events.publish(PICKUP_REQUESTED, {"return_id": str(request.id)})
        return await self._detail(request, seller=True)

    async def seller_receive(self, context: SellerContext, number: str) -> ReturnDetail:
        request = await self._of_shop(context, number, lock=True)
        await self._receive(request, self._actor(context))
        return await self._detail(request, seller=True)

    # ------------------------------------------------------------------ the admin
    async def admin_list(
        self, status: str | None, overdue: bool, cursor: str | None, limit: int
    ) -> CursorPage[ReturnOut]:
        older = utcnow() - timedelta(hours=SELLER_HOURS) if overdue else None
        return await self._page(
            cursor, limit, status="requested" if overdue else status, older_than=older
        )

    async def admin_get(self, number: str) -> ReturnDetail:
        return await self._detail(await self._require(number), admin=True)

    async def admin_decide(
        self, number: str, staff: Staff, approve: bool, reason: str | None = None
    ) -> ReturnDetail:
        request = await self._require(number, lock=True)
        self._waiting(request)
        if utcnow() <= self._deadline(request):
            raise SellerStillDeciding
        await self._decide(request, staff, approve, reason)
        return await self._detail(request, admin=True)

    async def admin_receive(self, number: str, staff: Staff) -> ReturnDetail:
        request = await self._require(number, lock=True)
        await self._receive(request, staff)
        return await self._detail(request, admin=True)

    # ------------------------------------------------------------------ steps
    @staticmethod
    def _waiting(request: ReturnRequest) -> None:
        if request.status != "requested":
            raise WrongReturnState(request.status)

    @staticmethod
    def _deadline(request: ReturnRequest) -> datetime:
        return request.created_at + timedelta(hours=SELLER_HOURS)

    async def _decide(
        self, request: ReturnRequest, actor: Staff, approve: bool, reason: str | None
    ) -> None:
        request.status = "approved" if approve else "rejected"
        request.decided_by, request.decided_at = actor.user_id, utcnow()
        request.decision_reason = reason
        if approve:
            # the courier that brought the parcel fetches it; a shop's own delivery stays its own
            booking = await self.shipping.booking_cost(request.seller_order_id)
            courier = booking.courier if booking else "manual"
            request.pickup_courier = courier
            if courier != "manual":
                await events.publish(PICKUP_REQUESTED, {"return_id": str(request.id)})
        await self.repo.flush()
        await self._audit(
            actor,
            "return.approve" if approve else "return.reject",
            request,
            {"reason": reason},
        )
        await self._changed(request)

    async def _receive(self, request: ReturnRequest, actor: Staff) -> None:
        if request.status not in ("approved", "pickup_booked"):
            raise WrongReturnState(request.status)
        lines = await self.repo.items_of([request.id])
        labels = await self.orders.item_labels([line.order_item_id for line in lines])
        variants = await self.orders.item_variants([line.order_item_id for line in lines])
        await self.catalog.restock_returned(
            [(variants[line.order_item_id], line.qty) for line in lines],
            reference_id=request.order_id,
            actor_id=actor.user_id,
        )
        request.status, request.received_at = "received", utcnow()
        await self.repo.flush()
        total = 0
        if request.resolution == "refund":
            for line in lines:
                total += await self.refunds.refund_for_return(
                    return_request_id=request.id,
                    seller_order_number=labels[line.order_item_id].seller_order_number,
                    order_item_id=line.order_item_id,
                    qty=line.qty,
                    method=request.refund_method,
                    reason=f"Return {request.number}",
                    actor=actor,
                )
        if request.resolution == "replacement" or total == 0:
            request.status = "closed"
            await self.repo.flush()
        await self._audit(actor, "return.receive", request, {"refund_poisha": total})
        await self._changed(request)

    # ------------------------------------------------------------------ the courier task
    async def claim_pickup(self, return_id: uuid.UUID) -> tuple[str, ShipmentRequest] | None:
        """(courier, what to fetch), or None when there is nothing to book."""
        request = await self.repo.request_by_id(return_id, lock=True)
        if (
            request is None
            or request.status != "approved"
            or request.pickup_courier in (None, "manual")
            or request.pickup_tracking_code
        ):
            return None
        parcel = await self.orders.parcel_for_shipping(request.seller_order_id)
        shop = await self.sellers.pickup_point(request.seller_id)
        if shop is None:
            request.pickup_error = "The shop has no pickup address."
            await self.repo.flush()
            return None
        quantity = sum(line.qty for line in await self.repo.items_of([request.id]))
        customer = Place(parcel.district, parcel.area, parcel.upazila, parcel.address)
        assert request.pickup_courier is not None  # noqa: S101
        return request.pickup_courier, ShipmentRequest(
            reference=request.number,
            recipient_name=shop.name,
            recipient_phone=shop.phone,
            destination=Place(shop.district, shop.area, None, shop.address),
            cod_amount_poisha=0,
            weight_grams=DEFAULT_GRAMS * quantity,
            quantity=quantity,
            description=f"Return {request.number} of order {parcel.number}",
            note="Return pickup: collect from the customer.",
            pickup_name=parcel.recipient_name,
            pickup_phone=parcel.recipient_phone,
            pickup=customer,
        )

    async def record_pickup(self, return_id: uuid.UUID, booking: Booking) -> None:
        request = await self.repo.request_by_id(return_id, lock=True)
        if request is not None and request.status == "approved":
            request.status = "pickup_booked"
            request.pickup_tracking_code = booking.tracking_code
            request.pickup_error = None
            await self.repo.flush()
            await self._changed(request)

    async def record_pickup_failure(self, return_id: uuid.UUID, message: str) -> None:
        request = await self.repo.request_by_id(return_id, lock=True)
        if request is not None and request.status == "approved":
            request.pickup_error = message[:300]
            await self.repo.flush()
            await self.accounts.notify_in_app(
                request.seller_id,
                "seller_return_pickup_failed",
                f"The pickup for return {request.number} could not be booked: {message[:150]} "
                "Check with the courier, then press Book pickup again.",
            )

    # ------------------------------------------------------------------ the SMS
    async def sms_for(self, return_id: uuid.UUID) -> tuple[str, str] | None:
        """(phone, text) telling the customer where the return stands."""
        request = await self.repo.request_by_id(return_id)
        if request is None:
            return None
        parcel = await self.orders.parcel_for_shipping(request.seller_order_id)
        words = {
            "requested": "was received. The shop answers within 48 hours.",
            "approved": "is approved. We will collect the item.",
            "rejected": f"was not approved: {(request.decision_reason or '')[:100]}",
            "pickup_booked": f"pickup is booked, tracking {request.pickup_tracking_code}.",
            "received": "arrived. Your refund is being prepared.",
            "refunded": "is refunded. Thank you for your patience.",
            "closed": "is closed.",
        }
        return (
            parcel.recipient_phone,
            f"{get_company().name}: your return {request.number} {words[request.status]}",
        )

    async def _changed(self, request: ReturnRequest) -> None:
        await events.publish(RETURN_CHANGED, {"return_id": str(request.id)})

    # ------------------------------------------------------------------ output
    async def _require(self, number: str, *, lock: bool = False) -> ReturnRequest:
        request = await self.repo.request(number.strip().upper(), lock=lock)
        if request is None:
            raise ReturnNotFound
        return request

    async def _page(self, cursor: str | None, limit: int, **filters: Any) -> CursorPage[ReturnOut]:
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.requests(after=after, limit=limit + 1, **filters)
        page = rows[:limit]
        return CursorPage(
            items=await self._outs(page),
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if len(rows) > limit
            else None,
        )

    async def _outs(self, requests: list[ReturnRequest]) -> list[ReturnOut]:
        ids = [r.id for r in requests]
        lines = await self.repo.items_of(ids)
        refunds = await self.repo.refunds_of(ids)
        labels = await self.orders.item_labels([line.order_item_id for line in lines])
        shops = await self.sellers.contacts(list({r.seller_id for r in requests}))
        out = []
        for r in requests:
            mine = [line for line in lines if line.return_request_id == r.id]
            amounts = {
                x.order_item_id: x.amount_poisha for x in refunds if x.return_request_id == r.id
            }
            total = sum(amounts.values())
            first = labels[mine[0].order_item_id]
            out.append(
                ReturnOut(
                    number=r.number,
                    order_number=first.order_number,
                    seller_order_number=first.seller_order_number,
                    customer_name=first.customer_name,
                    shop_name=shops[r.seller_id].shop_name if r.seller_id in shops else "",
                    status=r.status,
                    reason=r.reason,
                    description=r.description,
                    resolution=r.resolution,
                    refund_method=r.refund_method,
                    items=[
                        ReturnLineOut(
                            order_item_id=line.order_item_id,
                            name=labels[line.order_item_id].name,
                            qty=line.qty,
                            refund_poisha=amounts.get(line.order_item_id, 0),
                            refund_display=format_tk(amounts.get(line.order_item_id, 0)),
                        )
                        for line in mine
                    ],
                    refund_total_poisha=total,
                    refund_total_display=format_tk(total),
                    decision_reason=r.decision_reason,
                    pickup_courier=r.pickup_courier,
                    pickup_tracking_code=r.pickup_tracking_code,
                    pickup_error=r.pickup_error,
                    seller_deadline=self._deadline(r),
                    created_at=r.created_at,
                    received_at=r.received_at,
                    photo_count=len(r.photo_keys),
                )
            )
        return out

    async def _detail(
        self, request: ReturnRequest, *, seller: bool = False, admin: bool = False
    ) -> ReturnDetail:
        (out,) = await self._outs([request])
        urls = [
            await signed_link(key, f"{request.number}-photo-{n}")
            for n, key in enumerate(request.photo_keys, start=1)
        ]
        waiting = request.status == "requested"
        late = utcnow() > self._deadline(request)
        decide = waiting and ((seller and not late) or (admin and late))
        return ReturnDetail(
            **out.model_dump(),
            photo_urls=urls,
            can_approve=decide,
            can_reject=decide,
            can_receive=(seller or admin) and request.status in ("approved", "pickup_booked"),
            can_book_pickup=seller and request.status == "approved" and bool(request.pickup_error),
        )

    async def _audit(
        self, actor: Staff, action: str, request: ReturnRequest, after: dict[str, object]
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type="return",
            entity_id=str(request.id),
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            after={"number": request.number, "status": request.status, **after},
            ip=actor.ip,
        )
