"""Business rule tests for payments (cash on delivery)."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.payments.repository import PaymentsRepository
from app.modules.payments.service import PaymentsService
from tests.factories.checkout import fill, make_buyer, order


async def test_cash_on_delivery_life(db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    await order(db_session, buyer)
    from sqlalchemy import text

    order_id = await db_session.scalar(text("SELECT id FROM orders"))
    service = PaymentsService(PaymentsRepository(db_session))
    await service.change_amount(order_id, 100)
    paid = await service.get(order_id)
    assert paid is not None and (paid.status, paid.amount_poisha) == ("pending", 100)
    await service.mark_collected(order_id, 90)
    paid = await service.get(order_id)
    assert paid is not None and paid.status == "collected" and paid.collected_at is not None
    # a finished payment is never changed again
    await service.change_amount(order_id, 1)
    await service.mark_failed(order_id)
    paid = await service.get(order_id)
    assert paid is not None and (paid.status, paid.amount_poisha) == ("collected", 90)


async def test_no_payment(db_session: AsyncSession) -> None:
    service = PaymentsService(PaymentsRepository(db_session))
    nobody = uuid.uuid4()
    assert await service.get(nobody) is None
    await service.mark_failed(nobody)
    await service.mark_collected(nobody, 1)
    await service.change_amount(nobody, 1)
