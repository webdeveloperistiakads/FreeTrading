"""Courier interface: quote, book, label, track, cancel.

Phase: 5
"""

from abc import ABC, abstractmethod
from typing import Any


class Courier(ABC):
    @abstractmethod
    async def quote(self, shipment: dict[str, Any]) -> dict[str, Any]:
        """Return the delivery fee for a shipment."""

    @abstractmethod
    async def book(self, shipment: dict[str, Any]) -> str:
        """Book a pickup and return the tracking code."""

    @abstractmethod
    async def label(self, tracking_code: str) -> bytes:
        """Return the printable label."""

    @abstractmethod
    async def track(self, tracking_code: str) -> dict[str, Any]:
        """Return the current status of a parcel."""

    @abstractmethod
    async def cancel(self, tracking_code: str) -> None:
        """Cancel a booking."""
