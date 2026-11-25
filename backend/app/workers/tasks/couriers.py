"""Book pickups, poll status as backup to webhooks.

Phase: 5
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="couriers.book_pickup")
def book_pickup() -> None:
    raise NotImplementedError("Phase 5")
