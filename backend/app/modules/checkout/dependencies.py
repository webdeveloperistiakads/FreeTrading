"""FastAPI dependencies specific to checkout.

Phase: 4
"""

from app.api.deps import DbSession
from app.modules.checkout.repository import CheckoutRepository
from app.modules.checkout.service import CheckoutService


def get_checkout_service(session: DbSession) -> CheckoutService:
    return CheckoutService(CheckoutRepository(session))
