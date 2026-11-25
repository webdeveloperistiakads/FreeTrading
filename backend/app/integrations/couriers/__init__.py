"""Courier companies and the courier factory.

Phase: 1
"""

from app.core.config import get_settings
from app.integrations.couriers.base import Courier
from app.integrations.couriers.fake import FakeCourier
from app.integrations.couriers.pathao import PathaoCourier
from app.integrations.couriers.redx import RedxCourier
from app.integrations.couriers.steadfast import SteadfastCourier


def get_courier(name: str | None = None) -> Courier:
    """Pick a courier by name; default is COURIER_DEFAULT (fake, pathao, steadfast, redx)."""
    choice = name or get_settings().COURIER_DEFAULT
    if choice == "pathao":
        return PathaoCourier()
    if choice == "steadfast":
        return SteadfastCourier()
    if choice == "redx":
        return RedxCourier()
    return FakeCourier()
