"""Daily: end prescriptions that ran out and remove files kept for 2 years after.

Phase: 7
"""

import asyncio

from app.core.db_limits import long_job, outside_wait
from app.event_handlers import register_all
from app.workers.celery_app import celery_app
from app.workers.db import task_session


async def run_cleanup() -> dict[str, int]:
    from app.modules.pharmacy.dependencies import build_pharmacy_service

    register_all()
    async with task_session() as session:
        await long_job(session, "pharmacy.daily")
        await outside_wait(session)  # old files are removed from storage
        return await build_pharmacy_service(session).expire_and_clean()


@celery_app.task(
    name="pharmacy.daily",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def daily() -> dict[str, int]:
    return asyncio.run(run_cleanup())
