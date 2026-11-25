"""Business rules for shipping; the only place other modules may call.

Phase: 5
"""

from app.modules.shipping.repository import ShippingRepository


class ShippingService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: ShippingRepository) -> None:
        self.repo = repo
