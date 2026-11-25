"""FastAPI dependencies specific to notifications.

Phase: 4
"""

from app.api.deps import DbSession
from app.modules.notifications.repository import NotificationsRepository
from app.modules.notifications.service import NotificationsService


def get_notifications_service(session: DbSession) -> NotificationsService:
    return NotificationsService(NotificationsRepository(session))
