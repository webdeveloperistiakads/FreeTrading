"""Timed jobs: weekly payouts, expire carts, retry failed SMS.

Phase: 1 (cleanup job); the others arrive in later phases
"""

from typing import Any

from celery.schedules import crontab

beat_schedule: dict[str, Any] = {
    "cleanup-idempotency-keys": {
        "task": "maintenance.cleanup_idempotency_keys",
        "schedule": crontab(minute=0),
    },
    "reindex-search": {
        "task": "search_index.reindex_all",
        "schedule": crontab(hour=2, minute=0),
    },
    "expire-carts": {"task": "cart.expire", "schedule": crontab(hour=4, minute=0)},
    "poll-couriers": {"task": "couriers.poll", "schedule": crontab(minute="*/30")},
    "cleanup-sessions": {
        "task": "maintenance.cleanup_sessions",
        "schedule": crontab(hour=3, minute=30),
    },
    # "weekly-payouts": {
    #     "task": "payouts.run_weekly",
    #     "schedule": crontab(day_of_week="sunday", hour=3, minute=0),
    # },
    # "retry-failed-sms": {"task": "sms.retry_failed", "schedule": crontab(minute="*/5")},
}
