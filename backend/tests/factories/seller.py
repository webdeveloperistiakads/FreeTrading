"""Shops with an owner, a product and a customer order, for Seller Center tests.

Phase: 5
"""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sellers.dependencies import build_seller_accounts
from app.modules.sellers.schemas import Permissions, SellerContext
from app.modules.shipping.dependencies import build_shipments_service
from app.modules.users.schemas import CurrentUser
from tests.factories import (
    Item,
    Shop,
    create_address,
    create_category,
    create_item,
    create_seller,
    create_shop,
    create_shop_member,
    create_user,
    seed_geo,
)
from tests.factories.checkout import Buyer, advance, fill, order

PICKUP = {
    "phone": "+8801811000000",
    "pickup_name": "Store keeper",
    "pickup_phone": "+8801811000001",
    "pickup_district": "Dhaka",
    "pickup_area": "Mirpur",
    "pickup_address": "House 3, Road 5, Mirpur 10",
}


def current_user(user_id: uuid.UUID, name: str = "Owner") -> CurrentUser:
    return CurrentUser(
        id=user_id,
        name=name,
        phone=None,
        email=None,
        roles=frozenset({"seller_owner"}),
        session_id=uuid.uuid4(),
    )


async def context_of(session: AsyncSession, user_id: uuid.UUID) -> SellerContext:
    return await build_seller_accounts(session).context(current_user(user_id))


def staff_context(context: SellerContext, **allowed: bool) -> SellerContext:
    """The same shop seen by a staff member with only these permissions."""
    return SellerContext(
        user=context.user,
        seller_id=context.seller_id,
        role="staff",
        permissions=Permissions(**allowed),
        shop_status=context.shop_status,
    )


@dataclass
class ShopWorld:
    """Two shops: `mine` belongs to `owner_id`, `theirs` to somebody else. A customer who can
    order from both."""

    owner_id: uuid.UUID
    context: SellerContext
    other: SellerContext
    mine: Item
    theirs: Item
    buyer: Buyer


async def make_world(session: AsyncSession, owner_id: uuid.UUID | None = None) -> ShopWorld:
    geo = await seed_geo(session)
    shop = await create_shop(session)  # kettle (shop one) and lamp (shop two)
    if owner_id is None:
        owner_id = (await create_user(session, name="Shop Owner", roles=())).id
    other_owner = (await create_user(session, name="Other Owner")).id
    await create_shop_member(session, owner_id, seller_id=shop.first.seller_id)
    await create_shop_member(session, other_owner, seller_id=shop.second.seller_id)
    for seller_id in (shop.first.seller_id, shop.second.seller_id):
        await set_shop(session, seller_id, **PICKUP)
    customer = (await create_user(session)).id
    buyer = Buyer(customer, await create_address(session, customer, geo), shop, geo)
    return ShopWorld(
        owner_id=owner_id,
        context=await context_of(session, owner_id),
        other=await context_of(session, other_owner),
        mine=shop.first,
        theirs=shop.second,
        buyer=buyer,
    )


async def set_shop(session: AsyncSession, seller_id: uuid.UUID, **values: object) -> None:
    columns = ", ".join(f"{k} = :{k}" for k in values)
    await session.execute(
        text(f"UPDATE sellers SET {columns} WHERE id = :seller_id"),  # noqa: S608 (test data)
        {**values, "seller_id": seller_id},
    )
    session.expire_all()


async def place(session: AsyncSession, world: ShopWorld, qty: int = 1) -> tuple[str, str]:
    """An order with one parcel from each shop: (my parcel number, their parcel number)."""
    await fill(session, world.buyer, (world.mine.variant_id, qty))
    await fill(session, world.buyer, (world.theirs.variant_id, 1))
    number = (await order(session, world.buyer)).order_number
    return f"{number}-A", f"{number}-B"


async def packed(session: AsyncSession, world: ShopWorld) -> str:
    mine, _ = await place(session, world)
    await advance(session, mine, "confirmed", "packed")
    return mine


async def booked(session: AsyncSession, world: ShopWorld, courier: str = "pathao") -> str:
    """A packed parcel with a courier booked. Returns the parcel number."""
    number = await packed(session, world)
    shipments = build_shipments_service(session)
    await shipments.book(world.context, number, courier)
    shipment_id = await session.scalar(
        text(
            "SELECT s.id FROM shipments s JOIN seller_orders o ON o.id = s.seller_order_id "
            "WHERE o.number = :n"
        ),
        {"n": number},
    )
    request = await shipments.claim_booking(shipment_id)
    assert request is not None  # noqa: S101
    from app.integrations.couriers import get_courier

    await shipments.record_booking(shipment_id, await get_courier(courier).book(request))
    return number


async def one(session: AsyncSession, query: str, **values: object) -> Any:
    return await session.scalar(text(query), values)


__all__ = [
    "PICKUP",
    "Shop",
    "ShopWorld",
    "booked",
    "context_of",
    "create_category",
    "create_item",
    "create_seller",
    "current_user",
    "make_world",
    "one",
    "packed",
    "place",
    "set_shop",
    "staff_context",
]
