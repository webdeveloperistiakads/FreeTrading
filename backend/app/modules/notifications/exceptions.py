"""Errors raised by notifications.

Phase: 4
"""

from app.core.errors import AppError


class NotificationsError(AppError):
    """Base error for the notifications module."""
