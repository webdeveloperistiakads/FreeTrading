"""Delivered parcels, payout accounts and admins, for the money tests.

Phase: 6
"""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.admin.schemas import Staff
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.sellers.dependencies import build_seller_accounts, get_seller_admin
from app.modules.sellers.schemas import PayoutAccountIn
from tests.factories import create_user
from tests.factories.checkout import advance, fill, order
from tests.factories.seller import ShopWorld, one

TO_DOOR = ("confirmed", "packed", "handed_to_courier", "out_for_delivery", "delivered")


async def staff(session: AsyncSession, role: str = "admin") -> Staff:
    user = await create_user(session, name="Staff", roles=(Role(role),))
    return Staff(user_id=user.id, role=role, ip="10.0.0.9")


async def priced(session: AsyncSession, world: ShopWorld, poisha: int) -> None:
    """Give my product this price."""
    await session.execute(
        text("UPDATE product_variants SET price_poisha = :p, stock = 100 WHERE id = :v"),
        {"p": poisha, "v": world.mine.variant_id},
    )
    session.expire_all()


async def placed(session: AsyncSession, world: ShopWorld, qty: int = 1) -> str:
    """An order with one parcel, from my shop. Returns the parcel number."""
    await fill(session, world.buyer, (world.mine.variant_id, qty))
    return f"{(await order(session, world.buyer)).order_number}-A"


async def parcel_id(session: AsyncSession, number: str) -> uuid.UUID:
    found: uuid.UUID = await one(
        session, "SELECT id FROM seller_orders WHERE number = :n", n=number
    )
    return found


async def delivered(session: AsyncSession, world: ShopWorld, qty: int = 1) -> str:
    """A parcel delivered with no courier booking, with its ledger entries written."""
    number = await placed(session, world, qty)
    await advance(session, number, *TO_DOOR)
    await build_ledger_service(session).record_delivery(await parcel_id(session, number))
    return number


async def entries(session: AsyncSession, seller_id: uuid.UUID) -> list[tuple[str, int]]:
    rows = await session.execute(
        text(
            "SELECT type, amount_poisha FROM seller_ledger_entries WHERE seller_id = :s "
            "ORDER BY created_at, id"
        ),
        {"s": seller_id},
    )
    return [(t, a) for t, a in rows.all()]


async def verified_account(session: AsyncSession, world: ShopWorld) -> uuid.UUID:
    account = await build_seller_accounts(session).add_payout_account(
        world.context,
        PayoutAccountIn(type="bkash", account_name="Keeper", account_number="01712345678"),
        ip=None,
    )
    await get_seller_admin(session).verify_payout_account(
        world.context.seller_id, account.id, await staff(session)
    )
    return account.id
