"""Online orders with the fake payment company, for payment tests.

Phase: 10
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.payments.base import ProviderState
from app.integrations.payments.fake import FakePaymentProvider
from app.modules.checkout.dependencies import get_checkout_service
from app.modules.checkout.schemas import PlaceIn, PlaceOut, QuoteIn
from app.modules.payments.online_dependencies import build_online_payments
from tests.factories.checkout import Buyer, fill


def switch_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ONLINE_PAYMENTS_ENABLED", True)
    monkeypatch.setattr(get_settings(), "PAYMENT_PROVIDER", "fake")


async def online_order(
    session: AsyncSession, buyer: Buyer, method: str = "bkash", *, filled: bool = False
) -> PlaceOut:
    """Place what is in the cart (one of each product unless `filled`) to be paid online."""
    if not filled:
        await fill(session, buyer)
    service = get_checkout_service(session)
    quote = await service.quote(buyer.user_id, QuoteIn(address_id=buyer.address_id))
    return await service.place(
        buyer.user_id,
        PlaceIn(
            address_id=buyer.address_id,
            expected_total_poisha=quote.total_poisha,
            payment_method=method,
        ),
        uuid.uuid4().hex,
    )


def payment_id(placed: PlaceOut) -> str:
    assert placed.redirect_url, "the payment was not started"
    return placed.redirect_url.rsplit("/", 1)[1]


async def decide(pid: str, state: ProviderState = "paid", amount: int | None = None) -> None:
    """The customer on the payment company's page. Our server is not told."""
    assert await FakePaymentProvider().decide(pid, state, amount) is not None


async def pay(
    session: AsyncSession, pid: str, state: ProviderState = "paid", amount: int | None = None
) -> str:
    """The customer pays and the callback is processed. Returns the attempt's status."""
    await decide(pid, state, amount)
    return await build_online_payments(session).confirm(pid)


async def run_out(session: AsyncSession, number: str, minutes: int = 1) -> uuid.UUID:
    """The hold ran out `minutes` ago. Returns the order id."""
    value = await session.scalar(
        text(
            "UPDATE orders SET pay_by = now() - make_interval(mins => :m) "
            "WHERE number = :n RETURNING id"
        ),
        {"m": minutes, "n": number},
    )
    assert isinstance(value, uuid.UUID)
    return value
