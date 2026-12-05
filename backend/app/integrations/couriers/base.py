"""Courier interface: quote, book, label, track, cancel, and reading each provider's webhooks.

Phase: 5

Our parcel statuses, which every provider status is mapped to:
    picked, in_transit, out_for_delivery, delivered, failed, returned
A provider status with no meaning for us (for example "pickup requested") maps to None.
"""

import hmac
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.money import bdt_to_poisha

COURIER_STATUSES = ("picked", "in_transit", "out_for_delivery", "delivered", "failed", "returned")


class CourierError(RuntimeError):
    """The courier could not do it (network, refused request, missing setting)."""


def fee_poisha(value: object) -> int:
    """A charge in taka from a courier's answer, as poisha. Read as text, never as a float."""
    try:
        return bdt_to_poisha(str(value))
    except (ArithmeticError, ValueError) as exc:
        raise CourierError("the courier sent a charge that is not a number") from exc


@dataclass(frozen=True)
class Place:
    district: str
    area: str
    upazila: str | None = None
    address: str = ""


@dataclass(frozen=True)
class ShipmentRequest:
    reference: str  # our parcel number
    recipient_name: str
    recipient_phone: str  # +8801XXXXXXXXX
    destination: Place
    cod_amount_poisha: int
    weight_grams: int
    quantity: int
    description: str
    note: str | None
    pickup_name: str
    pickup_phone: str
    pickup: Place


@dataclass(frozen=True)
class Booking:
    consignment_id: str
    tracking_code: str
    delivery_charge_poisha: int


@dataclass(frozen=True)
class CourierUpdate:
    status: str | None
    provider_status: str
    consignment_id: str | None = None
    tracking_code: str | None = None
    occurred_at: datetime | None = None
    raw: dict[str, Any] = field(default_factory=dict)


def normalise_key(value: str) -> str:
    """ "Out_For-Delivery " -> "out_for_delivery"."""
    return "_".join(
        value.strip().lower().replace("-", " ").replace(".", " ").replace("_", " ").split()
    )


def local_phone(phone: str) -> str:
    """+8801712345678 -> 01712345678 (what the courier APIs expect)."""
    return phone[3:] if phone.startswith("+88") else phone


def taka(poisha: int) -> int:
    """Whole taka, rounded half up (couriers collect whole amounts)."""
    return (poisha + 50) // 100


def parse_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def secret_matches(expected: str, given: str | None) -> bool:
    """False whenever no secret is configured: an unset secret never accepts anything."""
    return (
        bool(expected)
        and given is not None
        and hmac.compare_digest(expected.encode(), given.encode())
    )


class Courier(ABC):
    name: str

    @abstractmethod
    async def quote(self, destination: Place, weight_grams: int) -> int:
        """The delivery charge in poisha."""

    @abstractmethod
    async def book(self, shipment: ShipmentRequest) -> Booking:
        """Ask for a pickup."""

    async def label(self, tracking_code: str) -> bytes | None:
        """The provider's own label PDF, or None: we then print the Freya label."""
        return None

    @abstractmethod
    async def track(self, consignment_id: str, tracking_code: str) -> CourierUpdate | None:
        """Where the parcel is now, or None when the courier cannot say."""

    @abstractmethod
    async def cancel(self, consignment_id: str, tracking_code: str) -> None:
        """Cancel a booking that was not picked up. Raises CourierError when it cannot."""


class WebhookReader(ABC):
    """How one provider proves who it is and what its webhook says."""

    @staticmethod
    @abstractmethod
    def verify_webhook(headers: Mapping[str, str], query: Mapping[str, str]) -> bool:
        """headers has lower case names."""

    @staticmethod
    @abstractmethod
    def parse_webhook(payload: dict[str, Any]) -> CourierUpdate | None:
        """None when the message names no parcel."""
