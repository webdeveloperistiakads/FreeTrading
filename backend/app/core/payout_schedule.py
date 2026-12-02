"""When the weekly payout runs, for the Celery schedule and for what a shop is told.

Phase: seller center, real API check
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
# The run starts at 10:00 on that day in the app's time zone.
PAYOUT_HOUR = 10


def next_payout_date(now: datetime, weekday: str, timezone: str) -> date:
    """The day of the next payout run: today if it is the payout day and 10:00 has not come yet."""
    local = now.astimezone(ZoneInfo(timezone))
    ahead = (WEEKDAYS.index(weekday) - local.weekday()) % 7
    if ahead == 0 and local.hour >= PAYOUT_HOUR:
        ahead = 7
    return (local + timedelta(days=ahead)).date()
