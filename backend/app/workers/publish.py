"""Queue a background task from a web request or another task, without ever failing it.

Phase: 1, D (Redis outage)

When the queue (the Celery broker) cannot be reached, the task is written to the table
deferred_tasks and the beat job "tasks.redeliver" queues it later. The caller carries on: an order
is placed whether or not its text message can be queued right now.

After a failure the broker is left alone for a few seconds, so that a request with several tasks
waits for the connection timeout once, not once for each.
"""

import asyncio
import logging
import time
from typing import Any

from celery import Task

from app.workers import db

logger = logging.getLogger("freya.publish")

LEAVE_ALONE_SECONDS = 10.0
_down_until = 0.0


def reset() -> None:
    """For tests: forget that the broker was down."""
    global _down_until
    _down_until = 0.0


async def queue(task: Task, *args: Any, keep: bool = True) -> bool:
    """True when the task is in the queue now. Otherwise it is kept for later, unless keep=False
    (a login code: useless later, and it must not be stored)."""
    global _down_until
    if time.monotonic() >= _down_until:
        try:
            # off the event loop: other requests go on while this one waits for the broker
            await asyncio.to_thread(task.delay, *args)
            return True
        except Exception as exc:
            _down_until = time.monotonic() + LEAVE_ALONE_SECONDS
            logger.warning(
                "the task queue is unreachable",
                extra={"task": task.name, "error": type(exc).__name__},
            )
    if not keep:
        logger.error("task dropped: the queue is unreachable", extra={"task": task.name})
        return False
    from app.modules.notifications.dependencies import build_notifications_service

    try:
        async with db.task_session() as session:
            await build_notifications_service(session).keep_task(task.name, list(args))
    except Exception:
        logger.exception("task lost: it could not be queued or kept", extra={"task": task.name})
        return False
    logger.warning("task kept to be queued later", extra={"task": task.name})
    return False
