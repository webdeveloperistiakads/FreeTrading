"""Pay sellers after the return window.

Phase: 6
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="payouts.run_weekly_payouts")
def run_weekly_payouts() -> None:
    raise NotImplementedError("Phase 6")
