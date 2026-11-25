"""Development courier: returns made-up tracking codes.

Phase: 1
"""

import itertools
from typing import Any

from app.integrations.couriers.base import Courier

_counter = itertools.count(1)


class FakeCourier(Courier):
    async def quote(self, shipment: dict[str, Any]) -> dict[str, Any]:
        return {"fee_poisha": 6000, "currency": "BDT"}

    async def book(self, shipment: dict[str, Any]) -> str:
        return f"FT-TEST-{next(_counter):04d}"

    async def label(self, tracking_code: str) -> bytes:
        return f"LABEL {tracking_code}".encode()

    async def track(self, tracking_code: str) -> dict[str, Any]:
        return {"tracking_code": tracking_code, "status": "in_transit"}

    async def cancel(self, tracking_code: str) -> None:
        return None
