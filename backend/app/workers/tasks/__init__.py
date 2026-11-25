"""Job definitions.

Phase: 1
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="ping")
def ping() -> str:
    """Health check for the worker."""
    return "pong"
