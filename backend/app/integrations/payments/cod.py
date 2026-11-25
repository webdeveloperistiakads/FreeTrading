"""Cash on delivery.

Phase: 4
"""

from typing import Any

from app.integrations.payments.base import PaymentProvider


class CodPayment(PaymentProvider):
    async def start(self, order_ref: str, amount_poisha: int) -> dict[str, Any]:
        raise NotImplementedError("Phase 4")

    async def confirm(self, payment_ref: str) -> dict[str, Any]:
        raise NotImplementedError("Phase 4")

    async def refund(self, payment_ref: str, amount_poisha: int) -> dict[str, Any]:
        raise NotImplementedError("Phase 4")
