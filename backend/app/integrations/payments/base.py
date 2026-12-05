"""PaymentProvider interface: what every online payment company must be able to do.

Phase: 10

Nothing a browser or a callback says about money is believed. Only verify(), a call from our server
to the provider, tells what really happened. Amounts are whole poisha.
"""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

ProviderState = Literal["paid", "pending", "failed", "cancelled"]


class PaymentError(Exception):
    """The provider could not be reached or refused. The message holds no secret and no body."""


@dataclass(frozen=True)
class PaymentOrder:
    number: str  # our order number
    reference: str  # unique for every attempt
    customer_phone: str


@dataclass(frozen=True)
class CreatedPayment:
    redirect_url: str  # where the customer's browser goes to pay
    provider_payment_id: str


@dataclass(frozen=True)
class ProviderStatus:
    state: ProviderState
    amount_poisha: int | None = None
    reference: str | None = None  # the provider's transaction id, shown on the invoice
    refunded_poisha: int | None = None  # None: the provider does not tell


@dataclass(frozen=True)
class RefundResult:
    reference: str


@dataclass(frozen=True)
class Callback:
    """A message that something happened to a payment. Only the id is used."""

    provider_payment_id: str


@dataclass(frozen=True)
class ProviderRecord:
    """One payment as the provider lists it (reconciliation)."""

    provider_payment_id: str
    status: ProviderStatus


class PaymentProvider(ABC):
    name: str  # saved with every payment

    @abstractmethod
    async def create_payment(
        self, order: PaymentOrder, amount_poisha: int, return_url: str
    ) -> CreatedPayment:
        """Start a payment. The customer is sent to redirect_url and comes back to return_url."""

    @abstractmethod
    async def verify(self, provider_payment_id: str) -> ProviderStatus:
        """Ask the provider, server to server, what really happened."""

    @abstractmethod
    async def refund(
        self, provider_payment_id: str, amount_poisha: int, *, reference: str = ""
    ) -> RefundResult:
        """Send money back. `reference` is ours, so a repeated call can be recognised."""

    @abstractmethod
    def parse_callback(
        self, headers: Mapping[str, str], query: Mapping[str, str], body: bytes
    ) -> Callback | None:
        """The payment a callback is about, or None when it names none."""

    async def list_payments(self, since: datetime) -> list[ProviderRecord] | None:
        """Every payment since then, or None when the provider offers no such list."""
        return None


def taka_text(amount_poisha: int) -> str:
    """12345 -> '123.45', without floating point numbers."""
    return f"{amount_poisha // 100}.{amount_poisha % 100:02d}"


def poisha_from_text(value: object) -> int | None:
    """'123.45', '123' or 123 -> poisha. None when it is not a plain amount."""
    text = str(value).strip()
    whole, dot, part = text.partition(".")
    if not whole.isdigit() or (dot and not (part.isdigit() and 1 <= len(part) <= 2)):
        return None
    return int(whole) * 100 + int(part.ljust(2, "0") or "0")
