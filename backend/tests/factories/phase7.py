"""Uploaded files, medicines and delivered parcels, for the Phase 7 tests.

Phase: 7
"""

import io
import uuid
from datetime import UTC, datetime

from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage import get_storage
from tests.factories import Item, create_category, create_item, users_service
from tests.factories.checkout import advance
from tests.factories.money import TO_DOOR, parcel_id, placed, priced
from tests.factories.seller import ShopWorld, set_shop


def picture(kind: str = "JPEG", size: tuple[int, int] = (40, 30)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (200, 80, 20)).save(out, format=kind)
    return out.getvalue()


PDF = b"%PDF-1.4 a prescription"


async def put(key: str, data: bytes | None = None) -> str:
    """What the browser does with a signed link: the file lands in storage."""
    await get_storage().put(key, data if data is not None else picture(), "image/jpeg")
    return key


async def medicine(session: AsyncSession, seller_id: uuid.UUID, name: str = "Insulin") -> Item:
    category = await create_category(session, f"medicine-{uuid.uuid4().hex[:6]}")
    return await create_item(
        session,
        seller_id=seller_id,
        category_id=category,
        name=name,
        price_poisha=50_000,
        is_medicine=True,
        needs_prescription=True,
    )


async def phone_of(session: AsyncSession, user_id: uuid.UUID) -> str:
    user = await users_service(session).get_user(user_id)
    assert user is not None and user.phone  # noqa: S101
    return user.phone


async def received_parcel(
    session: AsyncSession,
    world: ShopWorld,
    *,
    qty: int = 1,
    price: int = 100_000,
    at: datetime | None = None,
) -> tuple[str, uuid.UUID]:
    """A delivered parcel of my product at `price` (10% commission), booked in the ledger.
    Returns (parcel number, order item id)."""
    from app.modules.ledger.dependencies import build_ledger_service

    await set_shop(session, world.context.seller_id, commission_bps=1000)
    await priced(session, world, price)
    number = await placed(session, world, qty)
    await advance(session, number, *TO_DOOR)
    parcel = await parcel_id(session, number)
    if at is not None:
        await session.execute(
            text("UPDATE seller_orders SET cash_collected_at = :at WHERE id = :id"),
            {"at": at.astimezone(UTC), "id": parcel},
        )
        session.expire_all()
    await build_ledger_service(session).record_delivery(parcel)
    item = await session.scalar(
        text("SELECT id FROM order_items WHERE seller_order_id = :p"), {"p": parcel}
    )
    return number, item
