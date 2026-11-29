"""Payment jobs: release unpaid orders (every minute) and the daily reconciliation.

Phase: 10

Each job is safe to run twice. Every order is handled in its own transaction, so one bad order does
not stop the others.
"""

import asyncio
import logging
import uuid

from app.core import events
from app.event_handlers import register_all
from app.workers.celery_app import celery_app
from app.workers.db import task_session

logger = logging.getLogger("freya.payments")


async def run_expire_holds() -> int:
    from app.modules.payments.online_dependencies import build_online_payments

    register_all()
    async with task_session() as session:
        due: list[uuid.UUID] = await build_online_payments(session).overdue_order_ids()
    expired = 0
    for order_id in due:
        pending = events.start_collecting()
        try:
            async with task_session() as session:
                expired += await build_online_payments(session).expire_order(order_id)
        except Exception:
            await events.compensate()
            events.discard(pending)
            logger.exception("could not expire an unpaid order")
            continue
        await events.flush(pending)
    return expired


async def run_reconcile() -> dict[str, int]:
    from app.modules.payments.online_dependencies import build_online_payments

    register_all()
    pending = events.start_collecting()
    try:
        async with task_session() as session:
            result = await build_online_payments(session).reconcile()
    except BaseException:
        events.discard(pending)
        raise
    await events.flush(pending)
    return result.model_dump()


@celery_app.task(name="payments.expire_holds")
def expire_holds() -> int:
    return asyncio.run(run_expire_holds())


@celery_app.task(
    name="payments.reconcile",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def reconcile() -> dict[str, int]:
    return asyncio.run(run_reconcile())
