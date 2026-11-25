"""Pathao merchant API.

Phase: 5
"""

from typing import Any

from app.integrations.couriers.base import Courier


class PathaoCourier(Courier):
    async def quote(self, shipment: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError("Phase 5")

    async def book(self, shipment: dict[str, Any]) -> str:
        raise NotImplementedError("Phase 5")

    async def label(self, tracking_code: str) -> bytes:
        raise NotImplementedError("Phase 5")

    async def track(self, tracking_code: str) -> dict[str, Any]:
        raise NotImplementedError("Phase 5")

    async def cancel(self, tracking_code: str) -> None:
        raise NotImplementedError("Phase 5")
