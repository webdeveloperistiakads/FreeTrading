"""FastAPI dependencies specific to notifications.

Phase: 4
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession, ReadDbSession
from app.modules.notifications.repository import NotificationsRepository
from app.modules.notifications.service import NotificationsService


def build_notifications_service(session: AsyncSession) -> NotificationsService:
    return NotificationsService(NotificationsRepository(session))


def get_notifications_service(session: DbSession) -> NotificationsService:
    return build_notifications_service(session)


def get_sms_log_reader(session: ReadDbSession) -> NotificationsService:
    """For the SMS log pages, which only read: they may be a few seconds behind."""
    return build_notifications_service(session)
