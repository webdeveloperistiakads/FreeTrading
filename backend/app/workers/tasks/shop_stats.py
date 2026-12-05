"""Refresh the numbers on the shop cards from real orders. Runs every 10 minutes.

Phase: 6
"""

import asyncio

from app.core.db_limits import long_job
from app.event_handlers import register_all
from app.workers.celery_app import celery_app
from app.workers.db import task_session


async def run_refresh() -> int:
    from app.modules.orders.dependencies import build_orders_service
    from app.modules.returns.dependencies import build_returns_service

    register_all()
    async with task_session() as session:
        await long_job(session, "sellers.refresh_stats")
        refunded = await build_returns_service(session).refunded_parcel_ids()
        return await build_orders_service(session).refresh_shop_stats(refunded)


@celery_app.task(name="sellers.refresh_stats")
def refresh_shop_stats() -> int:
    return asyncio.run(run_refresh())
