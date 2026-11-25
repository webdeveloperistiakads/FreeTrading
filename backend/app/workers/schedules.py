"""Timed jobs: weekly payouts, expire carts, retry failed SMS.

Phase: 6
"""

from typing import Any

beat_schedule: dict[str, Any] = {
    # "weekly-payouts": {
    #     "task": "payouts.run_weekly",
    #     "schedule": crontab(day_of_week="sunday", hour=3, minute=0),
    # },
    # "expire-carts": {"task": "cart.expire", "schedule": crontab(minute="*/30")},
    # "retry-failed-sms": {"task": "sms.retry_failed", "schedule": crontab(minute="*/5")},
}
