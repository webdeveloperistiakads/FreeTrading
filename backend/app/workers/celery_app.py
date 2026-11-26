"""Celery app using Redis.

Phase: 1
"""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "freya",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.tasks",
        "app.workers.tasks.sms",
        "app.workers.tasks.couriers",
        "app.workers.tasks.images",
        "app.workers.tasks.invoices",
        "app.workers.tasks.maintenance",
        "app.workers.tasks.payouts",
        "app.workers.tasks.search_index",
    ],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone=settings.TIMEZONE,
    enable_utc=True,
)

from app.workers.schedules import beat_schedule  # noqa: E402

celery_app.conf.beat_schedule = beat_schedule
