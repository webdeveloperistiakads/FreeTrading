"""Courier companies and the courier factory.

Phase: 5

COURIERS_MODE=fake (the default): every courier is the fake one, nothing leaves the machine.
COURIERS_MODE=live: the real Pathao, Steadfast and RedX APIs.
"""

from app.core.config import get_settings
from app.integrations.couriers.base import Courier, CourierError, WebhookReader
from app.integrations.couriers.fake import FakeCourier
from app.integrations.couriers.pathao import PathaoCourier
from app.integrations.couriers.redx import RedxCourier
from app.integrations.couriers.steadfast import SteadfastCourier

__all__ = ["PROVIDERS", "Courier", "CourierError", "get_courier", "get_webhook_reader"]

_LIVE: dict[str, type[PathaoCourier] | type[SteadfastCourier] | type[RedxCourier]] = {
    "pathao": PathaoCourier,
    "steadfast": SteadfastCourier,
    "redx": RedxCourier,
}
PROVIDERS = tuple(_LIVE)


def get_courier(name: str) -> Courier:
    """The courier to book and track with. Raises CourierError for an unknown name."""
    if name not in _LIVE:
        raise CourierError(f"unknown courier: {name}")
    if get_settings().COURIERS_MODE != "live":
        return FakeCourier(name)
    return _LIVE[name]()


def get_webhook_reader(name: str) -> type[WebhookReader]:
    """Webhooks are checked and read the same way in both modes."""
    return _LIVE[name]
