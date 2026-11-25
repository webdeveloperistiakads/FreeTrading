"""PaymentProvider interface.

Phase: 4
"""

from abc import ABC, abstractmethod
from typing import Any


class PaymentProvider(ABC):
    @abstractmethod
    async def start(self, order_ref: str, amount_poisha: int) -> dict[str, Any]:
        """Start a payment and return what the client needs next."""

    @abstractmethod
    async def confirm(self, payment_ref: str) -> dict[str, Any]:
        """Confirm a payment."""

    @abstractmethod
    async def refund(self, payment_ref: str, amount_poisha: int) -> dict[str, Any]:
        """Refund all or part of a payment."""
