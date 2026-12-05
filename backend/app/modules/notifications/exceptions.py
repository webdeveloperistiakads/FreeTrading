"""Errors raised by notifications.

Phase: 1
"""

import uuid

from app.core.errors import AppError


class NotificationsError(AppError):
    """Base error for the notifications module."""


class NotificationNotFound(NotificationsError):
    def __init__(self, notification_id: uuid.UUID) -> None:
        super().__init__(
            "notification_not_found", "Notification not found.", 404, {"id": str(notification_id)}
        )
