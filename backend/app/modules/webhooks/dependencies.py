"""FastAPI dependencies specific to webhooks.

Phase: 5
"""

from app.api.deps import DbSession
from app.modules.webhooks.repository import WebhooksRepository
from app.modules.webhooks.service import WebhooksService


def get_webhooks_service(session: DbSession) -> WebhooksService:
    return WebhooksService(WebhooksRepository(session))
