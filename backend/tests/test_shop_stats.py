"""Shop card numbers from real orders, and the demo plans of the seed."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sellers.dependencies import build_plans_service, build_sellers_service
from app.modules.sellers.schemas import PlanIn
from app.workers.tasks import shop_stats
from tests.factories.checkout import advance
from tests.factories.money import TO_DOOR, delivered, placed
from tests.factories.seller import make_world


async def test_numbers_come_from_real_orders(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield db_session
        await db_session.flush()

    monkeypatch.setattr(shop_stats, "task_session", session)
    world = await make_world(db_session)
    shops = build_sellers_service(db_session)
    await delivered(db_session, world)  # in time, kept
    returned = await placed(db_session, world)
    await advance(db_session, returned, *TO_DOOR[:-1], "delivery_failed", "returned_to_seller")
    late = await placed(db_session, world)  # ordered 3 days ago, still not sent
    await db_session.execute(
        text(
            "UPDATE orders SET placed_at = now() - interval '3 days' WHERE id = "
            "(SELECT order_id FROM seller_orders WHERE number = :n)"
        ),
        {"n": late},
    )
    cancelled = await placed(db_session, world)
    await advance(db_session, cancelled, "cancelled")

    assert await shop_stats.run_refresh() == 1
    db_session.expire_all()
    mine = await shops.get_summary(world.context.seller_id)
    assert mine is not None
    assert (mine.orders_count, mine.ships_in_48h_pct, mine.return_rate_pct) == (3, 67, 50)
    other = await shops.get_summary(world.other.seller_id)
    assert other is not None and other.orders_count == 0


async def test_demo_plans_are_added_once(db_session: AsyncSession) -> None:
    plans = build_plans_service(db_session)
    demo = PlanIn(name="Starter", monthly_fee_poisha=0, commission_bps=800)
    assert await plans.seed_plan(demo) is True
    changed = demo.model_copy(update={"commission_bps": 100})
    assert await plans.seed_plan(changed) is False
    assert [p.commission_bps for p in await plans.all_plans()] == [800]
