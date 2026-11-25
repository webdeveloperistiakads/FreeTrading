"""FastAPI dependencies specific to payments.

Phase: 4
"""

from app.api.deps import DbSession
from app.modules.payments.repository import PaymentsRepository
from app.modules.payments.service import PaymentsService


def get_payments_service(session: DbSession) -> PaymentsService:
    return PaymentsService(PaymentsRepository(session))
