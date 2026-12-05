"""Business rules for payments; the only place other modules may call.

Phase: 4 (cash on delivery), 10 (online payments)

This file keeps the payment records and moves money back. What a payment means for its order (paid,
held, cancelled) is decided in online_service.py, which may call the orders module; the orders
module calls this one.
"""

import logging
import uuid
from datetime import UTC, datetime

from app.core.db_limits import outside_wait
from app.core.money import format_tk
from app.integrations.payments import get_payment_provider
from app.integrations.payments.base import PaymentError
from app.modules.payments.exceptions import PaymentRefundFailed, RefundTooMuch
from app.modules.payments.models import Payment, PaymentProblem
from app.modules.payments.repository import OPEN, PaymentsRepository
from app.modules.payments.schemas import PaymentOut

logger = logging.getLogger("freya.payments")


class PaymentsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: PaymentsRepository) -> None:
        self.repo = repo

    async def create_cod(self, order_id: uuid.UUID, amount_poisha: int) -> None:
        await self.repo.add(Payment(order_id=order_id, method="cod", amount_poisha=amount_poisha))

    async def create_online(self, order_id: uuid.UUID, method: str, amount_poisha: int) -> Payment:
        """A new attempt. The provider hears of it when it is started."""
        return await self.repo.add(
            Payment(
                order_id=order_id,
                method=method,
                amount_poisha=amount_poisha,
                created_at=datetime.now(UTC),  # two attempts of one transaction keep their order
            )
        )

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
            reference=row.provider_ref,
            paid_at=row.paid_at,
        )

    # ------------------------------------------------------------------ cash on delivery
    async def _cash(self, order_id: uuid.UUID) -> Payment | None:
        row = await self.repo.for_order(order_id, lock=True)
        if row is not None and row.method == "cod" and row.status == "pending":
            return row
        return None

    async def change_amount(self, order_id: uuid.UUID, amount_poisha: int) -> None:
        """Part of the order was cancelled: the rider collects less. Only while still pending."""
        row = await self._cash(order_id)
        if row is not None:
            row.amount_poisha = amount_poisha
            await self.repo.flush()

    async def mark_collected(self, order_id: uuid.UUID, amount_poisha: int) -> None:
        """The rider took the cash."""
        row = await self._cash(order_id)
        if row is not None:
            row.status = "collected"
            row.amount_poisha = amount_poisha
            row.collected_at = datetime.now(UTC)
            await self.repo.flush()

    async def mark_failed(self, order_id: uuid.UUID) -> None:
        """Nothing will be collected (cancelled, or every parcel came back)."""
        row = await self._cash(order_id)
        if row is not None:
            row.status = "failed"
            await self.repo.flush()

    # ------------------------------------------------------------------ online
    async def close_open(self, order_id: uuid.UUID, status: str) -> None:
        """Nobody waits for these attempts any more (a late payment is still noticed)."""
        for row in await self.repo.attempts(order_id):
            if row.method != "cod" and row.status == "pending":
                row.status = status
        await self.repo.flush()

    async def add_problem(
        self,
        kind: str,
        ref: str,
        detail: str,
        *,
        order_id: uuid.UUID | None = None,
        payment: Payment | None = None,
        provider_payment_id: str | None = None,
        expected_poisha: int | None = None,
        actual_poisha: int | None = None,
        refund_poisha: int | None = None,
    ) -> bool:
        """Write something a person has to look at. False when it is already on the list."""
        added = await self.repo.add_problem_once(
            kind=kind,
            ref=ref[:160],
            detail=detail[:300],
            order_id=order_id or (payment.order_id if payment else None),
            payment_id=payment.id if payment else None,
            method=payment.method if payment else None,
            provider_payment_id=provider_payment_id
            or (payment.provider_payment_id if payment else None),
            expected_poisha=expected_poisha,
            actual_poisha=actual_poisha,
            refund_poisha=refund_poisha,
        )
        if added:
            logger.warning("payment problem", extra={"kind": kind})
        return added

    async def refund_due(
        self, order_id: uuid.UUID, ref: str, amount_poisha: int, detail: str
    ) -> None:
        """A paid parcel will not reach the customer: an admin sends this money back."""
        row = await self.repo.for_order(order_id)
        if row is None or amount_poisha <= 0:
            return
        await self.add_problem("refund_due", ref, detail, payment=row, refund_poisha=amount_poisha)

    @staticmethod
    def refundable(row: Payment) -> int:
        return max(0, (row.paid_poisha or 0) - row.refunded_poisha)

    async def send_back(self, row: Payment, amount_poisha: int, reference: str) -> str:
        """Refund through the provider. `row` is locked by the caller. Returns their reference."""
        if row.provider_payment_id is None or amount_poisha > self.refundable(row):
            raise RefundTooMuch
        await outside_wait(self.repo.session)
        try:
            result = await get_payment_provider(row.method).refund(
                row.provider_payment_id, amount_poisha, reference=reference
            )
        except PaymentError as exc:
            logger.warning("refund failed", extra={"reason": str(exc)})
            raise PaymentRefundFailed from exc
        row.refunded_poisha += amount_poisha
        if self.refundable(row) == 0 and row.status not in OPEN:
            row.status = "refunded"
        await self.repo.flush()
        return result.reference

    async def refund_order(self, order_id: uuid.UUID, amount_poisha: int, reference: str) -> str:
        """Money back on an order that was paid online (a return)."""
        found = await self.repo.for_order(order_id)
        row = await self.repo.by_id(found.id, lock=True) if found else None
        if row is None or row.method == "cod" or row.status not in ("paid", "refunded"):
            raise RefundTooMuch
        return await self.send_back(row, amount_poisha, reference)

    @staticmethod
    def can_refund(problem: PaymentProblem, row: Payment | None) -> bool:
        if problem.status != "open" or not problem.refund_poisha or row is None:
            return False
        return 0 < problem.refund_poisha <= PaymentsService.refundable(row)
