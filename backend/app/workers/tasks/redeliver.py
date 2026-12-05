"""Queue the tasks that were kept while the queue was unreachable.

Phase: D (Redis outage)

Safe to run twice: each row is locked while it is queued, and keeps its id as the task id, so a
text message queued twice is still sent once (the SMS log knows the id).
"""

import asyncio
import logging
from typing import Any

from app.core.db_limits import outside_wait
from app.workers.celery_app import celery_app
from app.workers.db import task_session

logger = logging.getLogger("freya.publish")

PER_RUN = 500


async def _send(name: str, args: list[Any], task_id: str) -> None:
    await asyncio.to_thread(celery_app.send_task, name, args=args, task_id=task_id)


async def run_redeliver(limit: int = PER_RUN) -> int:
    from app.modules.notifications.dependencies import build_notifications_service

    sent = 0
    while sent < limit:
        try:
            # one short transaction for each, so a failure keeps only what was not queued
            async with task_session() as session:
                await outside_wait(session)
                if not await build_notifications_service(session).redeliver_one(_send):
                    break
        except Exception as exc:
            logger.warning(
                "kept tasks are still waiting: the queue is unreachable",
                extra={"error": type(exc).__name__},
            )
            break
        sent += 1
    if sent:
        logger.info("kept tasks queued", extra={"tasks": sent})
    return sent


@celery_app.task(name="tasks.redeliver")
def redeliver() -> int:
    return asyncio.run(run_redeliver())
