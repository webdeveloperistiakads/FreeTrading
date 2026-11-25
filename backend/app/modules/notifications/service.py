"""Business rules for notifications; the only place other modules may call.

Phase: 4
"""

from app.modules.notifications.repository import NotificationsRepository


class NotificationsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: NotificationsRepository) -> None:
        self.repo = repo
