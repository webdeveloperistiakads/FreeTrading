"""Errors raised by shipping.

Phase: 1
"""

from app.core.errors import AppError


class ShippingError(AppError):
    """Base error for the shipping module."""


class UnknownDeliveryZone(ShippingError):
    def __init__(self, key: str) -> None:
        super().__init__(
            "delivery_zone_not_found", "We cannot deliver to that area yet.", 404, {"zone": key}
        )
