"""The work queued after an order, and the scheduled cart job."""

import pytest

from app.core.config import get_settings
from app.modules.orders import events as order_events
from app.workers.schedules import beat_schedule
from app.workers.tasks.carts import expire_carts


async def test_order_placed_texts_and_queues(
    sms_outbox: list[tuple[str, str]], task_calls: dict[str, list[tuple[object, ...]]]
) -> None:
    payload = {
        "order_id": "abc",
        "number": "FT-261126-4821",
        "phone": "+8801712345678",
        "total_display": "Tk 1,250",
        "seller_order_numbers": ["FT-261126-4821-A"],
    }
    await order_events.text_customer(payload)
    await order_events.notify_sellers(payload)
    await order_events.queue_invoice(payload)
    assert sms_outbox == [
        (
            "+8801712345678",
            "Freya: order FT-261126-4821 placed. Total Tk 1,250, cash on delivery. "
            f"Track: {get_settings().site_link('/track')}",
        )
    ]
    assert task_calls["invoices"] == [("abc",)]


@pytest.mark.parametrize(("status", "rebuilt"), [("cancelled", 1), ("confirmed", 0)])
async def test_invoice_is_rebuilt_only_when_money_changes(
    task_calls: dict[str, list[tuple[object, ...]]], status: str, rebuilt: int
) -> None:
    await order_events.rebuild_invoice({"order_id": "abc", "status": status})
    assert len(task_calls["invoices"]) == rebuilt


def test_cart_expiry_is_scheduled() -> None:
    assert beat_schedule["expire-carts"]["task"] == expire_carts.name == "cart.expire"
