"""A sold out order is refused without locking the stock row (docs/db-performance.md).

Phase: D (flash sale)
"""

from typing import Any

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.modules.catalog.service import CatalogService
from app.modules.checkout.exceptions import CannotPlace
from tests.factories.checkout import fill, make_buyer, order


async def locks_taken(engine: AsyncEngine, action: Any) -> list[str]:
    seen: list[str] = []

    def note(conn: Any, cursor: Any, sql: str, *rest: Any) -> None:
        if "FOR UPDATE" in sql and "product_variants" in sql:
            seen.append(sql)

    event.listen(engine.sync_engine, "before_cursor_execute", note)
    try:
        await action()
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", note)
    return seen


async def test_a_sold_out_order_does_not_lock_the_stock(
    db_engine: AsyncEngine, db_session: AsyncSession
) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    first = buyer.shop.first.variant_id
    # it sells out between the cart and "place order"
    quoted = await _quote(db_session, buyer)
    await db_session.execute(
        text("UPDATE product_variants SET reserved = stock WHERE id = :v"), {"v": first}
    )

    async def refused() -> None:
        with pytest.raises(CannotPlace) as caught:
            await _place(db_session, buyer, quoted)
        assert caught.value.code == "out_of_stock"

    assert await locks_taken(db_engine, refused) == []


async def test_an_order_with_stock_is_still_made_under_the_lock(
    db_engine: AsyncEngine, db_session: AsyncSession
) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    assert await locks_taken(db_engine, lambda: order(db_session, buyer))


async def test_stock_freed_in_between_goes_the_locked_way(
    db_engine: AsyncEngine, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)

    async def short(self: CatalogService, wanted: Any) -> bool:
        return True  # sold out at the first look, free again at the second

    monkeypatch.setattr(CatalogService, "short_of_stock", short)
    assert await locks_taken(db_engine, lambda: order(db_session, buyer))


async def _quote(session: AsyncSession, buyer: Any) -> int:
    from app.modules.checkout.dependencies import get_checkout_service
    from app.modules.checkout.schemas import QuoteIn

    quote = await get_checkout_service(session).quote(
        buyer.user_id, QuoteIn(address_id=buyer.address_id)
    )
    return quote.total_poisha


async def _place(session: AsyncSession, buyer: Any, total: int) -> None:
    import uuid

    from app.modules.checkout.dependencies import get_checkout_service
    from app.modules.checkout.schemas import PlaceIn

    await get_checkout_service(session).place(
        buyer.user_id,
        PlaceIn(address_id=buyer.address_id, expected_total_poisha=total),
        uuid.uuid4().hex,
    )
