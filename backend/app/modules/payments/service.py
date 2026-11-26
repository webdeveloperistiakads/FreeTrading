"""Business rules for payments; the only place other modules may call.

Phase: 4. Cash on delivery only: the payment is "pending" until the parcels are delivered.
"""

import uuid
from datetime import UTC, datetime

from app.core.money import format_tk
from app.modules.payments.models import Payment
from app.modules.payments.repository import PaymentsRepository
from app.modules.payments.schemas import PaymentOut


class PaymentsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: PaymentsRepository) -> None:
        self.repo = repo

    async def create_cod(self, order_id: uuid.UUID, amount_poisha: int) -> None:
        await self.repo.add(Payment(order_id=order_id, method="cod", amount_poisha=amount_poisha))

    async def get(self, order_id: uuid.UUID) -> PaymentOut | None:
        row = await self.repo.for_order(order_id)
        if row is None:
            return None
        return PaymentOut(
            method=row.method,
            status=row.status,
            amount_poisha=row.amount_poisha,
            amount_display=format_tk(row.amount_poisha),
            collected_at=row.collected_at,
        )

    async def change_amount(self, order_id: uuid.UUID, amount_poisha: int) -> None:
        """Part of the order was cancelled: the rider collects less. Only while still pending."""
        row = await self.repo.for_order(order_id, lock=True)
        if row is not None and row.status == "pending":
            row.amount_poisha = amount_poisha
            await self.repo.flush()

    async def mark_collected(self, order_id: uuid.UUID, amount_poisha: int) -> None:
        """The rider took the cash."""
        row = await self.repo.for_order(order_id, lock=True)
        if row is not None and row.status == "pending":
            row.status = "collected"
            row.amount_poisha = amount_poisha
            row.collected_at = datetime.now(UTC)
            await self.repo.flush()

    async def mark_failed(self, order_id: uuid.UUID) -> None:
        """Nothing will be collected (cancelled, or every parcel came back)."""
        row = await self.repo.for_order(order_id, lock=True)
        if row is not None and row.status == "pending":
            row.status = "failed"
            await self.repo.flush()
