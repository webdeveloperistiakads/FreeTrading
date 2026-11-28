"""FastAPI dependencies specific to payments.

Phase: 4
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.modules.payments.repository import PaymentsRepository
from app.modules.payments.service import PaymentsService


def build_payments_service(session: AsyncSession) -> PaymentsService:
    return PaymentsService(PaymentsRepository(session))


def get_payments_service(session: DbSession) -> PaymentsService:
    return build_payments_service(session)
