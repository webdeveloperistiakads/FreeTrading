"""Money jobs: ledger entries of a delivered parcel, the weekly payouts, plan renewals.

Phase: 6

Each job is safe to run twice: entries and payouts can only be written once.
"""

import asyncio
import uuid

from app.core import events
from app.core.db_limits import long_job
from app.event_handlers import register_all
from app.workers.celery_app import celery_app
from app.workers.db import task_session


async def run_record_delivery(seller_order_id: str) -> bool:
    from app.modules.ledger.dependencies import build_ledger_service

    register_all()
    async with task_session() as session:
        return await build_ledger_service(session).record_delivery(uuid.UUID(seller_order_id))


async def run_weekly_payouts() -> int:
    from app.modules.ledger.dependencies import build_ledger_service

    register_all()
    pending = events.start_collecting()
    try:
        async with task_session() as session:
            result = await build_ledger_service(session).run_payouts()
    except BaseException:
        events.discard(pending)
        raise
    await events.flush(pending)
    return result.created


async def run_daily_money() -> dict[str, int]:
    """Catch up on lost delivery entries and renew the plans that ran out."""
    from app.modules.ledger.dependencies import build_ledger_service

    register_all()
    async with task_session() as session:
        await long_job(session, "ledger.daily")
        caught_up = await build_ledger_service(session).reconcile()
    async with task_session() as session:
        await long_job(session, "ledger.daily")
        renewed = await build_ledger_service(session).renew_subscriptions()
    return {"entries": caught_up, "renewed": renewed}


@celery_app.task(
    name="ledger.record_delivery",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def record_delivery(seller_order_id: str) -> bool:
    return asyncio.run(run_record_delivery(seller_order_id))


@celery_app.task(
    name="payouts.run_weekly",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def weekly_payouts() -> int:
    return asyncio.run(run_weekly_payouts())


@celery_app.task(
    name="ledger.daily",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def daily_money() -> dict[str, int]:
    return asyncio.run(run_daily_money())
