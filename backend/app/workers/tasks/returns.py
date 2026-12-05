"""Reverse courier bookings and the customer's return messages.

Phase: 7

Like a delivery booking, a pickup is never retried by itself: the shop presses the button again.
"""

import asyncio
import logging
import uuid

from app.core import events
from app.event_handlers import register_all
from app.integrations.couriers import CourierError, get_courier
from app.workers.celery_app import celery_app
from app.workers.db import task_session
from app.workers.publish import queue
from app.workers.tasks.sms import send_sms

logger = logging.getLogger("freya.returns")


async def run_pickup(return_id: str) -> str:
    from app.modules.returns.dependencies import build_return_requests

    register_all()
    key = uuid.UUID(return_id)
    async with task_session() as session:
        claimed = await build_return_requests(session).claim_pickup(key)
    if claimed is None:
        return "skipped"
    courier, request = claimed
    pending = events.start_collecting()
    try:
        try:
            booking = await get_courier(courier).book(request)
        except Exception as exc:  # whatever went wrong, the shop must see it
            logger.warning("return pickup failed", extra={"courier": courier, "error": str(exc)})
            message = str(exc) if isinstance(exc, CourierError) else "The courier did not answer."
            async with task_session() as session:
                await build_return_requests(session).record_pickup_failure(key, message)
            result = "failed"
        else:
            async with task_session() as session:
                await build_return_requests(session).record_pickup(key, booking)
            result = "booked"
    except BaseException:
        events.discard(pending)
        raise
    await events.flush(pending)
    return result


async def run_text(return_id: str) -> bool:
    from app.modules.returns.dependencies import build_return_requests

    register_all()
    async with task_session() as session:
        found = await build_return_requests(session).sms_for(uuid.UUID(return_id))
    if found is None:
        return False
    await queue(send_sms, *found, "return_update")
    return True


@celery_app.task(name="returns.book_pickup")
def book_pickup(return_id: str) -> str:
    return asyncio.run(run_pickup(return_id))


@celery_app.task(
    name="returns.text",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def text_return(return_id: str) -> bool:
    return asyncio.run(run_text(return_id))
