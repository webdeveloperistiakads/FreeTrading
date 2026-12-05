"""Celery app using Redis.

Phase: 1
"""

import asyncio
from typing import Any

from celery import Celery, signals

from app.core import metrics
from app.core.config import get_settings
from app.core.logging import configure_logging, configure_sentry

settings = get_settings()


@signals.setup_logging.connect
def _worker_logging(**_: Any) -> None:
    """The worker logs like the API (JSON with the extra fields, secrets and phone numbers
    masked), so in development the fake SMS provider's text, with the code, can be read."""
    configure_logging(settings.DEBUG)
    configure_sentry(settings.SENTRY_DSN, settings.ENV)


@signals.task_postrun.connect
def _write_metrics(**_: Any) -> None:
    """Add what this task counted (slow queries) to the totals."""
    if metrics.pending():
        asyncio.run(metrics.flush())


celery_app = Celery(
    "freya",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks",
        "app.workers.tasks.sms",
        "app.workers.tasks.carts",
        "app.workers.tasks.couriers",
        "app.workers.tasks.images",
        "app.workers.tasks.invoices",
        "app.workers.tasks.maintenance",
        "app.workers.tasks.payments",
        "app.workers.tasks.redeliver",
        "app.workers.tasks.payouts",
        "app.workers.tasks.returns",
        "app.workers.tasks.pharmacy",
        "app.workers.tasks.email",
        "app.workers.tasks.search_index",
        "app.workers.tasks.shop_stats",
    ],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone=settings.TIMEZONE,
    enable_utc=True,
    # No code reads a task's result. Without this, queuing a task also contacts the result store,
    # which retries about 20 times when Redis is down while the web request waits.
    task_ignore_result=True,
    # A web request that queues a task must not hang when the broker is unreachable: one try,
    # short timeouts; app/workers/publish.py keeps the task for later.
    task_publish_retry=False,
    broker_connection_timeout=1,
    broker_transport_options={
        "socket_connect_timeout": 0.5,
        "socket_timeout": 0.75,
        # kombu's own reconnect loop when publishing: none (the worker has its own, below this)
        "max_retries": 0,
    },
)

from app.workers.schedules import beat_schedule  # noqa: E402

celery_app.conf.beat_schedule = beat_schedule
