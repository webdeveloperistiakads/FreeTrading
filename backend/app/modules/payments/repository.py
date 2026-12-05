"""All database queries for payments.

Phase: 4
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.payments.models import Payment, PaymentProblem

# money has moved: one of these is what the order shows
SETTLED = ("collected", "paid", "refunded")
# an attempt that may still turn out to be paid
OPEN = ("pending", "failed", "cancelled", "expired")


class PaymentsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, payment: Payment) -> Payment:
        self.session.add(payment)
        await self.session.flush()
        return payment

    async def for_order(self, order_id: uuid.UUID, *, lock: bool = False) -> Payment | None:
        """The payment the order stands on: the one with money, else the newest attempt."""
        query = (
            select(Payment)
            .where(Payment.order_id == order_id)
            .order_by(Payment.status.in_(SETTLED).desc(), Payment.created_at.desc(), Payment.id)
            .limit(1)
        )
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def attempts(self, order_id: uuid.UUID) -> list[Payment]:
        query = (
            select(Payment)
            .where(Payment.order_id == order_id)
            .order_by(Payment.created_at, Payment.id)
            .execution_options(populate_existing=True)
        )
        return list((await self.session.execute(query)).scalars())

    async def by_id(self, payment_id: uuid.UUID, *, lock: bool = False) -> Payment | None:
        query = select(Payment).where(Payment.id == payment_id)
        if lock:
            query = query.with_for_update()
        return (
            await self.session.execute(query.execution_options(populate_existing=True))
        ).scalar_one_or_none()

    async def by_provider_payment_id(self, provider_payment_id: str) -> Payment | None:
        query = select(Payment).where(Payment.provider_payment_id == provider_payment_id)
        return (
            await self.session.execute(query.execution_options(populate_existing=True))
        ).scalar_one_or_none()

    async def started_since(self, since: datetime, limit: int) -> list[Payment]:
        """Online attempts the provider knows, touched since then (reconciliation)."""
        query = (
            select(Payment)
            .where(
                Payment.method != "cod",
                Payment.provider_payment_id.is_not(None),
                or_(Payment.created_at >= since, Payment.paid_at >= since),
            )
            .order_by(Payment.created_at)
            .limit(limit)
            .execution_options(populate_existing=True)
        )
        return list((await self.session.execute(query)).scalars())

    async def online_page(
        self, status: str | None, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[Payment]:
        query = select(Payment).where(Payment.method != "cod")
        if status:
            query = query.where(Payment.status == status)
        if after is not None:
            query = query.where(tuple_(Payment.created_at, Payment.id) < after)
        query = query.order_by(Payment.created_at.desc(), Payment.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    # ------------------------------------------------------------------ problems
    async def add_problem_once(self, **values: Any) -> bool:
        result = await self.session.execute(
            insert(PaymentProblem)
            .values(id=uuid.uuid4(), **values)
            .on_conflict_do_nothing(constraint="uq_payment_problems_kind_ref")
            .returning(PaymentProblem.id)
        )
        return result.scalar_one_or_none() is not None

    async def problem(self, problem_id: uuid.UUID, *, lock: bool = False) -> PaymentProblem | None:
        query = select(PaymentProblem).where(PaymentProblem.id == problem_id)
        if lock:
            query = query.with_for_update()
        return (
            await self.session.execute(query.execution_options(populate_existing=True))
        ).scalar_one_or_none()

    async def problems_page(
        self, status: str | None, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[PaymentProblem]:
        query = select(PaymentProblem)
        if status:
            query = query.where(PaymentProblem.status == status)
        if after is not None:
            query = query.where(tuple_(PaymentProblem.created_at, PaymentProblem.id) < after)
        query = query.order_by(PaymentProblem.created_at.desc(), PaymentProblem.id.desc())
        query = query.limit(limit).execution_options(populate_existing=True)
        return list((await self.session.execute(query)).scalars())

    async def flush(self) -> None:
        await self.session.flush()
