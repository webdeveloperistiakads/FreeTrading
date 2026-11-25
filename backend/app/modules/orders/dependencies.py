"""FastAPI dependencies specific to orders.

Phase: 4
"""

from app.api.deps import DbSession
from app.modules.orders.repository import OrdersRepository
from app.modules.orders.service import OrdersService


def get_orders_service(session: DbSession) -> OrdersService:
    return OrdersService(OrdersRepository(session))
