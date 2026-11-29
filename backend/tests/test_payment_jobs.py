"""The two timed payment jobs, each run the way the worker runs it.

Phase: 10
"""

from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.payments.online_service import OnlinePaymentsService
from app.workers.celery_app import celery_app
from app.workers.schedules import beat_schedule
from app.workers.tasks import payments as jobs
from tests.factories.checkout import make_buyer
from tests.factories.payments import decide, online_order, payment_id, run_out, switch_on


def test_both_jobs_are_scheduled() -> None:
    names = {entry["task"] for entry in beat_schedule.values()}
    assert {"payments.expire_holds", "payments.reconcile"} <= names
    assert "app.workers.tasks.payments" in celery_app.conf.include


async def test_the_jobs(
    app_db: async_sessionmaker[AsyncSession], monkeypatch: pytest.MonkeyPatch
) -> None:
    switch_on(monkeypatch)
    numbers = []
    async with app_db() as session:
        buyer = await make_buyer(session)
        for _ in range(3):
            placed = await online_order(session, buyer)
            numbers.append(placed.order_number)
            if len(numbers) == 3:
                await decide(payment_id(placed))  # paid, nobody told us
        await session.commit()
    assert await jobs.run_expire_holds() == 0  # none is due
    async with app_db() as session:
        for number in numbers[:2]:
            await run_out(session, number)
        await session.commit()
    real = OnlinePaymentsService.expire_order
    seen: list[Any] = []

    async def first_one_breaks(self: OnlinePaymentsService, order_id: Any) -> bool:
        seen.append(order_id)
        if len(seen) == 1:
            raise RuntimeError("broken order")
        return await real(self, order_id)

    monkeypatch.setattr(OnlinePaymentsService, "expire_order", first_one_breaks)
    assert await jobs.run_expire_holds() == 1  # the broken one did not stop the other
    monkeypatch.setattr(OnlinePaymentsService, "expire_order", real)
    assert await jobs.run_expire_holds() == 1
    result = await jobs.run_reconcile()
    assert result["checked"] == 3 and result["new_problems"] == 1
    async with app_db() as session:
        found = (
            await session.execute(text("SELECT status, payment_status FROM orders ORDER BY status"))
        ).all()
    assert [tuple(r) for r in found] == [
        ("cancelled", "unpaid"),
        ("cancelled", "unpaid"),
        ("pending", "paid"),
    ]
