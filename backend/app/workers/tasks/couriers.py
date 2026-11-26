"""Book pickups, withdraw bookings, process courier webhooks, and poll as a backup.

Phase: 5

Booking is not retried by Celery: a lost answer must not book a parcel twice. A failed booking
shows on the order and the shop can book again.
"""

import asyncio
import logging
import uuid

from app.event_handlers import register_all
from app.integrations.couriers import CourierError, get_courier
from app.workers.celery_app import celery_app
from app.workers.db import task_session

logger = logging.getLogger("freya.couriers")


async def run_booking(shipment_id: str) -> str:
    from app.modules.shipping.dependencies import build_shipments_service

    register_all()
    key = uuid.UUID(shipment_id)
    # 1. take the booking and commit, so a second copy of this task does nothing
    async with task_session() as session:
        service = build_shipments_service(session)
        request = await service.claim_booking(key)
        if request is None:
            return "skipped"
        courier = await service.courier_of(key)
    # 2. talk to the courier with no transaction open
    try:
        booking = await get_courier(courier).book(request)
    except Exception as exc:  # whatever went wrong, the shop must see it and be able to retry
        logger.warning("courier booking failed", extra={"courier": courier, "error": str(exc)})
        message = str(exc) if isinstance(exc, CourierError) else "The courier could not be reached."
        async with task_session() as session:
            await build_shipments_service(session).record_booking_failure(key, message)
        return "failed"
    # 3. record the answer
    async with task_session() as session:
        await build_shipments_service(session).record_booking(key, booking)
    return "booked"


async def run_cancel(seller_order_id: str) -> bool:
    from app.modules.shipping.dependencies import build_shipments_service

    register_all()
    async with task_session() as session:
        return await build_shipments_service(session).cancel_for_parcel(uuid.UUID(seller_order_id))


async def run_webhook(inbox_id: str) -> str:
    from app.core import events
    from app.modules.webhooks.dependencies import build_webhooks_service

    register_all()
    pending = events.start_collecting()
    try:
        async with task_session() as session:
            result = await build_webhooks_service(session).process(uuid.UUID(inbox_id))
    except BaseException:
        events.discard(pending)
        raise
    await events.flush(pending)  # texts and invoices only after the commit
    return result


async def run_poll() -> int:
    """Ask the courier about parcels that sent no news for 6 hours, and pick up webhooks whose
    task was lost. Returns how many parcels got news."""
    from app.core import events
    from app.modules.shipping.dependencies import build_shipments_service
    from app.modules.webhooks.dependencies import build_webhooks_service

    register_all()
    async with task_session() as session:
        await build_shipments_service(session).fail_stuck_bookings()
    async with task_session() as session:
        stale = await build_shipments_service(session).stale_shipments()
        waiting = await build_webhooks_service(session).waiting()
    for inbox_id in waiting:
        await run_webhook(str(inbox_id))
    updated = 0
    for courier, consignment, tracking in stale:
        try:
            update = await get_courier(courier).track(consignment, tracking)
        except CourierError as exc:
            logger.warning("courier tracking failed", extra={"courier": courier, "error": str(exc)})
            continue
        if update is None:
            continue
        pending = events.start_collecting()
        try:
            async with task_session() as session:
                await build_shipments_service(session).apply_update(courier, update)
        except Exception:
            events.discard(pending)
            logger.exception("could not apply a courier status")
            continue
        await events.flush(pending)
        updated += 1
    return updated


@celery_app.task(name="couriers.book_pickup")
def book_pickup(shipment_id: str) -> str:
    return asyncio.run(run_booking(shipment_id))


@celery_app.task(
    name="couriers.cancel_booking",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def cancel_booking(seller_order_id: str) -> bool:
    return asyncio.run(run_cancel(seller_order_id))


@celery_app.task(
    name="couriers.process_webhook",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def process_webhook(inbox_id: str) -> str:
    return asyncio.run(run_webhook(inbox_id))


@celery_app.task(name="couriers.poll")
def poll() -> int:
    return asyncio.run(run_poll())
