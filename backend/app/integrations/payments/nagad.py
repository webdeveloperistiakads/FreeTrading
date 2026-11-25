"""Nagad (later).

Phase: 8
"""

from typing import Any

from app.integrations.payments.base import PaymentProvider


class NagadPayment(PaymentProvider):
    async def start(self, order_ref: str, amount_poisha: int) -> dict[str, Any]:
        raise NotImplementedError("Phase 8")

    async def confirm(self, payment_ref: str) -> dict[str, Any]:
        raise NotImplementedError("Phase 8")

    async def refund(self, payment_ref: str, amount_poisha: int) -> dict[str, Any]:
        raise NotImplementedError("Phase 8")
