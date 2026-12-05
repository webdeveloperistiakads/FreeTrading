"""FastAPI dependencies specific to webhooks.

Phase: 5
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.payments.online_dependencies import build_online_payments
from app.modules.shipping.dependencies import build_shipments_service
from app.modules.webhooks.repository import WebhooksRepository
from app.modules.webhooks.service import WebhooksService


def build_webhooks_service(session: AsyncSession) -> WebhooksService:
    return WebhooksService(
        WebhooksRepository(session),
        build_shipments_service(session),
        build_online_payments(session),
    )


def get_webhooks_service(session: DbSession) -> WebhooksService:
    return build_webhooks_service(session)


WebhooksSvc = Annotated[WebhooksService, Depends(get_webhooks_service)]
