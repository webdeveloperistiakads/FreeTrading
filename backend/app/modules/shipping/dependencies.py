"""FastAPI dependencies specific to shipping.

Phase: 5
"""

from app.api.deps import DbSession
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.service import ShippingService


def get_shipping_service(session: DbSession) -> ShippingService:
    return ShippingService(ShippingRepository(session))
