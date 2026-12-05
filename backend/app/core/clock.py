"""The time of day, in one place that a test can replace (lockouts, idle sessions, invites).

Phase: admin 2
"""

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC)
