"""A logged in customer with a stocked cart, for cart, checkout and order tests.

Phase: 4
"""

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cart.dependencies import build_cart_service
from app.modules.checkout.dependencies import get_checkout_service
from app.modules.checkout.schemas import PlaceIn, PlaceOut, QuoteIn
from app.modules.orders.dependencies import build_orders_service
from tests.factories import Geo, Shop, create_address, create_shop, create_user, seed_geo


@dataclass
class Buyer:
    user_id: uuid.UUID
    address_id: uuid.UUID
    shop: Shop
    geo: Geo


async def make_buyer(
    session: AsyncSession, user_id: uuid.UUID | None = None, *, stock: int = 10
) -> Buyer:
    """A shop with two products and a customer with a saved Inside Dhaka address."""
    geo = await seed_geo(session)
    shop = await create_shop(session, stock=stock)
    if user_id is None:
        user_id = (await create_user(session)).id
    return Buyer(user_id, await create_address(session, user_id, geo), shop, geo)


async def fill(session: AsyncSession, buyer: Buyer, *lines: tuple[uuid.UUID, int]) -> None:
    """Put (variant, qty) lines in the cart; without lines, one of each product."""
    service = build_cart_service(session)
    wanted = lines or ((buyer.shop.first.variant_id, 1), (buyer.shop.second.variant_id, 1))
    for variant_id, qty in wanted:
        await service.add_item(buyer.user_id, variant_id, qty)


async def order(session: AsyncSession, buyer: Buyer, coupon: str | None = None) -> PlaceOut:
    """Quote what is in the cart and place it."""
    service = get_checkout_service(session)
    quote = await service.quote(
        buyer.user_id, QuoteIn(address_id=buyer.address_id, coupon_code=coupon)
    )
    return await service.place(
        buyer.user_id,
        PlaceIn(
            address_id=buyer.address_id,
            coupon_code=coupon,
            expected_total_poisha=quote.total_poisha,
        ),
        uuid.uuid4().hex,
    )


async def advance(session: AsyncSession, number: str, *statuses: str) -> None:
    service = build_orders_service(session)
    for status in statuses:
        await service.move_status(number, status, actor_type="system")


def idempotency(key: str | None = None) -> dict[str, str]:
    return {"Idempotency-Key": key or uuid.uuid4().hex}
