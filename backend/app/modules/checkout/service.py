"""Business rules for checkout; the only place other modules may call.

Phase: 4

quote()  prices the cart (or the ticked lines) for one address and lists what is wrong with it.
place()  does the same again under row locks, in one transaction, and turns it into an order.
         The same Idempotency-Key never makes a second order.
         An online order is saved first and only then announced to the payment company, so no
         stock row stays locked while we wait for it. Shops hear of it when it is paid.
"""

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import events
from app.core.idempotency import with_idempotency_key
from app.core.money import format_tk
from app.modules.cart.schemas import CartLineRef
from app.modules.cart.service import CartService, live_price
from app.modules.catalog.schemas import SellableVariant
from app.modules.catalog.service import CatalogService
from app.modules.checkout.exceptions import CannotPlace, CartEmpty, TotalChanged
from app.modules.checkout.schemas import (
    BLOCKING,
    CouponOut,
    PlaceIn,
    PlaceOut,
    Problem,
    ProblemCode,
    QuoteGroup,
    QuoteIn,
    QuoteLine,
    QuoteOut,
)
from app.modules.locations.service import LocationsService
from app.modules.orders.schemas import NewOrder, NewOrderItem, ShippingSnapshot
from app.modules.orders.service import ORDER_PLACED, OrdersService
from app.modules.payments.online_service import OnlinePaymentsService, require_online
from app.modules.pharmacy.service import PharmacyService
from app.modules.promotions.exceptions import CouponInvalid
from app.modules.promotions.schemas import CouponQuote, FlashOffer
from app.modules.promotions.service import PromotionsService
from app.modules.sellers.service import SellerAccountsService, SellersService
from app.modules.shipping.service import ShippingService
from app.modules.users.schemas import AddressOut
from app.modules.users.service import UsersService

logger = logging.getLogger("freya.checkout")


@dataclass
class _Priced:
    """A quote plus what placing the order needs from the same calculation."""

    quote: QuoteOut
    variants: dict[uuid.UUID, SellableVariant]
    offers: dict[uuid.UUID, FlashOffer]
    coupon: CouponQuote | None
    prescriptions: dict[uuid.UUID, uuid.UUID]


class CheckoutService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        session: AsyncSession,
        cart: CartService,
        catalog: CatalogService,
        promotions: PromotionsService,
        shipping: ShippingService,
        sellers: SellersService,
        users: UsersService,
        locations: LocationsService,
        pharmacy: PharmacyService,
        orders: OrdersService,
        shop_accounts: SellerAccountsService,
        online: OnlinePaymentsService,
    ) -> None:
        # Only for the idempotency record, which lives in the same transaction as the order.
        self.session = session
        self.cart = cart
        self.catalog = catalog
        self.promotions = promotions
        self.shipping = shipping
        self.sellers = sellers
        self.users = users
        self.locations = locations
        self.pharmacy = pharmacy
        self.orders = orders
        self.shop_accounts = shop_accounts
        self.online = online

    @staticmethod
    def _selected(lines: list[CartLineRef], item_ids: list[uuid.UUID] | None) -> list[CartLineRef]:
        if item_ids is not None:
            wanted = set(item_ids)
            lines = [line for line in lines if line.item_id in wanted]
        if not lines:
            raise CartEmpty
        return lines

    async def _zone(self, user_id: uuid.UUID, data: QuoteIn) -> str:
        if data.address_id is not None:
            return (await self.users.get_address(user_id, data.address_id)).delivery_zone
        address = data.address
        assert address is not None  # noqa: S101  (the schema needs one of the two)
        if address.district_id is None:
            assert address.delivery_zone is not None  # noqa: S101
            return address.delivery_zone
        inside = await self.locations.is_delivery_inside_dhaka(
            address.district_id, address.upazila_id, address.area
        )
        return await self.shipping.zone_key_for(inside)

    async def _price(
        self,
        user_id: uuid.UUID,
        lines: list[CartLineRef],
        zone: str,
        coupon_code: str | None,
        *,
        lock: bool,
    ) -> _Priced:
        ids = [line.variant_id for line in lines]
        variants = await self.catalog.sellable_variants(ids, lock=lock)
        offers = await self.promotions.flash_offers(ids)
        shops = await self.sellers.get_summaries(list({v.seller_id for v in variants.values()}))
        prescriptions = await self.pharmacy.approved_prescriptions(
            user_id, [v.product_id for v in variants.values() if v.needs_prescription]
        )

        problems: list[Problem] = []

        def problem(code: ProblemCode, message: str, line: CartLineRef, **extra: int) -> None:
            problems.append(
                Problem(
                    code=code,
                    message=message,
                    item_id=line.item_id,
                    variant_id=line.variant_id,
                    blocking=code in BLOCKING,
                    **extra,
                )
            )

        by_seller: dict[uuid.UUID, list[QuoteLine]] = {}
        for line in lines:
            variant = variants[line.variant_id]
            offer = offers.get(line.variant_id)
            price = live_price(variant, offer)
            name = variant.product_name
            if not variant.active:
                problem("inactive", f"{name} is not for sale right now.", line)
            elif line.qty > variant.available:
                message = (
                    f"Only {variant.available} of {name} left in stock."
                    if variant.available
                    else f"{name} is out of stock."
                )
                problem("out_of_stock", message, line, available=variant.available)
            elif offer and offer.left > 0:
                if line.qty > offer.left:
                    problem(
                        "sold_out",
                        f"Only {offer.left} of {name} left at the flash sale price.",
                        line,
                        available=offer.left,
                    )
                bought = await self.orders.flash_units_bought(user_id, offer.item_id)
                allowed = max(0, offer.per_user_limit - bought)
                if line.qty > allowed:
                    message = (
                        f"Flash sale: you can buy {allowed} more of {name}."
                        if allowed
                        else f"Flash sale: you already bought the most allowed of {name}."
                    )
                    problem("flash_limit", message, line, available=allowed)
            if variant.needs_prescription and variant.product_id not in prescriptions:
                problem(
                    "needs_prescription",
                    f"{name} needs an approved prescription before it can be ordered.",
                    line,
                )
            if price != line.price_at_add_poisha:
                problem(
                    "price_changed",
                    f"The price of {name} changed from "
                    f"{format_tk(line.price_at_add_poisha)} to {format_tk(price)}.",
                    line,
                    old_price_poisha=line.price_at_add_poisha,
                    new_price_poisha=price,
                )
            if offer and offer.left > 0:
                list_price = variant.price_poisha
            else:
                list_price = variant.compare_at_price_poisha or price
            by_seller.setdefault(variant.seller_id, []).append(
                QuoteLine(
                    item_id=line.item_id,
                    variant_id=line.variant_id,
                    product_id=variant.product_id,
                    product_slug=variant.product_slug,
                    product_name=name,
                    variant_name=variant.variant_name,
                    image_url=variant.image_url,
                    seller_id=variant.seller_id,
                    qty=line.qty,
                    unit_price_poisha=price,
                    unit_price_display=format_tk(price),
                    list_price_poisha=max(list_price, price),
                    line_total_poisha=price * line.qty,
                    line_total_display=format_tk(price * line.qty),
                    needs_prescription=variant.needs_prescription,
                )
            )

        subtotals = {
            seller: sum(x.line_total_poisha for x in group) for seller, group in by_seller.items()
        }
        subtotal = sum(subtotals.values())
        coupon: CouponQuote | None = None
        coupon_out: CouponOut | None = None
        if coupon_code:
            try:
                coupon = await self.promotions.quote_coupon(
                    coupon_code, user_id, subtotals, lock=lock
                )
                coupon_out = CouponOut(
                    code=coupon.code,
                    applied=True,
                    message=f"{format_tk(coupon.discount_poisha)} off your order.",
                )
            except CouponInvalid as exc:
                coupon_out = CouponOut(code=coupon_code.upper(), applied=False, message=exc.message)
                problems.append(Problem(code="coupon_invalid", message=exc.message, blocking=False))
        discount = coupon.discount_poisha if coupon else 0
        fee = await self.shipping.order_delivery_fee(zone, list(by_seller))
        total = subtotal + fee - discount
        groups = [
            QuoteGroup(
                seller_id=seller,
                seller_slug=shops[seller].slug if seller in shops else "",
                seller_name=shops[seller].name if seller in shops else "",
                subtotal_poisha=subtotals[seller],
                subtotal_display=format_tk(subtotals[seller]),
                discount_poisha=coupon.by_seller.get(seller, 0) if coupon else 0,
                lines=group,
            )
            for seller, group in by_seller.items()
        ]
        quote = QuoteOut(
            groups=groups,
            delivery_zone=zone,
            subtotal_poisha=subtotal,
            subtotal_display=format_tk(subtotal),
            delivery_fee_poisha=fee,
            delivery_fee_display=format_tk(fee),
            discount_poisha=discount,
            discount_display=format_tk(discount),
            total_poisha=total,
            total_display=format_tk(total),
            coupon=coupon_out,
            problems=problems,
            can_place=not any(p.blocking for p in problems),
        )
        return _Priced(quote, variants, offers, coupon, prescriptions)

    async def quote(self, user_id: uuid.UUID, data: QuoteIn) -> QuoteOut:
        lines = self._selected(await self.cart.lines(user_id), data.item_ids)
        zone = await self._zone(user_id, data)
        return (await self._price(user_id, lines, zone, data.coupon_code, lock=False)).quote

    # ------------------------------------------------------------------ placing
    async def place(self, user_id: uuid.UUID, data: PlaceIn, key: str) -> PlaceOut:
        online = data.payment_method != "cod"
        if online:
            require_online(data.payment_method)

        async def action() -> tuple[int, dict[str, object]]:
            result = await self._place(user_id, data)
            return 201, result.model_dump(mode="json")

        _, body = await with_idempotency_key(
            self.session,
            key=key,
            user_id=user_id,
            request_payload=data.model_dump(mode="json"),
            action=action,
        )
        placed = PlaceOut.model_validate(body)
        if online:
            await self._start_payment(user_id, placed)
        return placed

    async def _start_payment(self, user_id: uuid.UUID, placed: PlaceOut) -> None:
        # the order is kept whatever the payment company answers: it can be paid again
        await self.session.commit()
        try:
            placed.redirect_url = await self.online.ensure_started(user_id, placed.order_number)
        except Exception:
            logger.warning("could not start the payment of a new order", exc_info=True)
            await self.session.rollback()

    async def _snapshot(self, address: AddressOut) -> ShippingSnapshot:
        division, district, upazila = await self.locations.place_names(
            address.division_id, address.district_id, address.upazila_id
        )
        return ShippingSnapshot(
            name=address.recipient_name,
            phone=address.phone,
            division=division,
            district=district,
            upazila=upazila,
            area=address.area,
            line=address.address_line,
        )

    async def _place(self, user_id: uuid.UUID, data: PlaceIn) -> PlaceOut:
        # Lock order: cart, variants (by id), flash rows, coupon.
        lines = self._selected(await self.cart.lock(user_id), data.item_ids)
        if data.item_ids is not None and len(lines) != len(set(data.item_ids)):
            raise CartEmpty  # a ticked item left the cart in the meantime
        address = await self.users.get_address(user_id, data.address_id)
        # Sold out already? Then say so without queueing for the rows: with many buyers for one
        # item, that queue held every database connection of the API.
        lock = not await self.catalog.short_of_stock({line.variant_id: line.qty for line in lines})
        priced = await self._price(
            user_id, lines, address.delivery_zone, data.coupon_code, lock=lock
        )
        if not lock and not any(p.blocking for p in priced.quote.problems):
            # stock came free in between: go on the usual way, under the lock
            priced = await self._price(
                user_id, lines, address.delivery_zone, data.coupon_code, lock=True
            )
        quote = priced.quote
        body = quote.model_dump(mode="json")
        blocking = next((p for p in quote.problems if p.blocking), None)
        if blocking:
            raise CannotPlace(blocking.code, blocking.message, body)
        if data.coupon_code and priced.coupon is None:
            message = quote.coupon.message if quote.coupon else "That voucher code is not valid."
            raise CannotPlace("coupon_invalid", message, body)
        if quote.total_poisha != data.expected_total_poisha:
            raise TotalChanged(body)

        order_id = uuid.uuid4()
        # Stock, then flash rows, each in id order.
        for line in sorted(lines, key=lambda x: x.variant_id):
            await self.catalog.reserve_stock(
                line.variant_id, line.qty, reference_id=order_id, actor_id=user_id
            )
        flash_items: dict[uuid.UUID, uuid.UUID] = {}
        for line in sorted(lines, key=lambda x: x.variant_id):
            offer = priced.offers.get(line.variant_id)
            if offer and offer.left > 0:
                await self.promotions.reserve_flash(offer, line.qty)
                flash_items[line.variant_id] = offer.item_id

        items = []
        for group in quote.groups:
            for quoted in group.lines:
                variant = priced.variants[quoted.variant_id]
                items.append(
                    NewOrderItem(
                        product_id=variant.product_id,
                        variant_id=variant.variant_id,
                        seller_id=variant.seller_id,
                        product_name=variant.product_name,
                        product_slug=variant.product_slug,
                        variant_name=variant.variant_name,
                        sku=variant.sku,
                        image_key=variant.image_key,
                        unit_price_poisha=quoted.unit_price_poisha,
                        list_price_poisha=quoted.list_price_poisha,
                        qty=quoted.qty,
                        return_days=variant.return_days,
                        needs_prescription=variant.needs_prescription,
                        prescription_id=priced.prescriptions.get(variant.product_id),
                        flash_sale_item_id=flash_items.get(variant.variant_id),
                    )
                )
        placed = await self.orders.create_order(
            NewOrder(
                id=order_id,
                user_id=user_id,
                address=await self._snapshot(address),
                delivery_zone=quote.delivery_zone,
                delivery_fee_poisha=quote.delivery_fee_poisha,
                items=items,
                coupon_id=priced.coupon.coupon_id if priced.coupon else None,
                discount_by_seller=priced.coupon.by_seller if priced.coupon else {},
                note=data.note or None,
                payment_method=data.payment_method,
            )
        )
        if priced.coupon:
            await self.promotions.redeem_coupon(priced.coupon, user_id, order_id)
        await self.cart.remove_lines(user_id, [line.item_id for line in lines])

        total_display = format_tk(placed.total_poisha)
        if data.payment_method == "cod":
            for number, seller_id, amount in zip(
                placed.seller_order_numbers,
                placed.seller_ids,
                placed.seller_order_amounts,
                strict=True,
            ):
                await self.shop_accounts.notify_new_order(seller_id, number, amount)
            await events.publish(
                ORDER_PLACED,
                {
                    "order_id": str(placed.id),
                    "number": placed.number,
                    "phone": address.phone,
                    "total_display": total_display,
                    "seller_order_numbers": placed.seller_order_numbers,
                },
            )
        return PlaceOut(
            order_number=placed.number,
            status=placed.status,
            total_poisha=placed.total_poisha,
            total_display=total_display,
            seller_order_numbers=placed.seller_order_numbers,
            payment_method=data.payment_method,
        )
