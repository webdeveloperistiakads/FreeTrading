"""Development and test courier: books at once with made-up codes and never calls anyone.

Phase: 5

It stands in for any provider (`FakeCourier("pathao")`). Status changes arrive as webhooks in that
provider's format, sent by hand or by a test.
"""

import secrets
from typing import ClassVar

from app.core.config import get_settings
from app.integrations.couriers.base import (
    Booking,
    Courier,
    CourierError,
    CourierUpdate,
    Place,
    ShipmentRequest,
)


class FakeCourier(Courier):
    # Everything "booked" or "cancelled" in this process, so tests can read it.
    booked: ClassVar[list[tuple[str, ShipmentRequest]]] = []
    cancelled: ClassVar[list[str]] = []
    # Tests set these: what track() answers per tracking code, and a booking that must fail.
    updates: ClassVar[dict[str, CourierUpdate]] = {}
    fail_with: ClassVar[str | None] = None

    def __init__(self, name: str = "fake") -> None:
        self.name = name

    @classmethod
    def reset(cls) -> None:
        cls.booked.clear()
        cls.cancelled.clear()
        cls.updates.clear()
        cls.fail_with = None

    async def quote(self, destination: Place, weight_grams: int) -> int:
        s = get_settings()
        inside = destination.district.strip().lower() == "dhaka"
        return s.INSIDE_DHAKA_FEE_POISHA if inside else s.OUTSIDE_DHAKA_FEE_POISHA

    async def book(self, shipment: ShipmentRequest) -> Booking:
        if self.fail_with:
            raise CourierError(self.fail_with)
        self.booked.append((self.name, shipment))
        code = secrets.token_hex(5).upper()
        charge = await self.quote(shipment.destination, shipment.weight_grams)
        return Booking(f"FAKE-C-{code}", f"FAKE-{self.name.upper()}-{code}", charge)

    async def track(self, consignment_id: str, tracking_code: str) -> CourierUpdate | None:
        return self.updates.get(tracking_code)

    async def cancel(self, consignment_id: str, tracking_code: str) -> None:
        self.cancelled.append(tracking_code)
