"""Business rules for orders; the only place other modules may call.

Phase: 4
"""

from app.modules.orders.repository import OrdersRepository


class OrdersService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: OrdersRepository) -> None:
        self.repo = repo
