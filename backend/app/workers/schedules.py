"""Timed jobs: weekly payouts, expire carts, retry failed SMS.

Phase: 1 (cleanup job), 6 (money); the others arrive in later phases
"""

from typing import Any

from celery.schedules import crontab

from app.core.config import get_settings
from app.core.payout_schedule import PAYOUT_HOUR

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
    # the next months of the monthly tables, long before they are needed
    "partitions": {"task": "maintenance.partitions", "schedule": crontab(hour=0, minute=45)},
    "cleanup-staff": {
        "task": "maintenance.cleanup_staff",
        "schedule": crontab(hour=3, minute=40),
    },
    "cleanup-sessions": {
        "task": "maintenance.cleanup_sessions",
        "schedule": crontab(hour=3, minute=30),
    },
    # 10:00 on PAYOUT_WEEKDAY in the app's time zone (Asia/Dhaka)
    "weekly-payouts": {
        "task": "payouts.run_weekly",
        "schedule": crontab(
            day_of_week=get_settings().PAYOUT_WEEKDAY[:3], hour=PAYOUT_HOUR, minute=0
        ),
    },
    "shop-stats": {"task": "sellers.refresh_stats", "schedule": crontab(minute="*/10")},
    "pharmacy-daily": {"task": "pharmacy.daily", "schedule": crontab(hour=1, minute=30)},
    "daily-money": {"task": "ledger.daily", "schedule": crontab(hour=5, minute=0)},
    # tasks kept while the queue was unreachable
    "redeliver-tasks": {"task": "tasks.redeliver", "schedule": crontab(minute="*")},
    "payment-holds": {"task": "payments.expire_holds", "schedule": crontab(minute="*")},
    "payment-reconciliation": {
        "task": "payments.reconcile",
        "schedule": crontab(hour=6, minute=0),
    },
    # "retry-failed-sms": {"task": "sms.retry_failed", "schedule": crontab(minute="*/5")},
}
