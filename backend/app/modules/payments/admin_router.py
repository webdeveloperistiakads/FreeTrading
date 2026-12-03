"""Admin: online payments and the list of payment problems. Admins only.

Phase: 10

These stay available with online payments switched off, so earlier payments can still be handled.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import may
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.payments.online_dependencies import OnlinePayments
from app.modules.payments.schemas import (
    AdminPaymentOut,
    PaymentState,
    ProblemOut,
    ProblemStatus,
    ReconcileOut,
    ReviewProblemIn,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Limit = Annotated[int, Query(ge=1, le=100)]


@router.get(
    "/payments", response_model=CursorPage[AdminPaymentOut], summary="Online payments, newest first"
)
async def payments(
    staff: Annotated[Staff, may("payments")],
    service: OnlinePayments,
    status: PaymentState | None = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[AdminPaymentOut]:
    return await service.admin_payments(status, cursor, limit)


@router.post(
    "/payments/reconcile",
    response_model=ReconcileOut,
    summary="Compare with the payment companies now (also runs daily)",
)
async def reconcile(
    staff: Annotated[Staff, may("payments", "edit")], service: OnlinePayments
) -> ReconcileOut:
    return await service.reconcile(staff)


@router.get(
    "/payment-problems",
    response_model=CursorPage[ProblemOut],
    summary="Payments a person has to look at, newest first",
)
async def problems(
    staff: Annotated[Staff, may("payments")],
    service: OnlinePayments,
    status: ProblemStatus | None = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[ProblemOut]:
    return await service.problems(status, cursor, limit)


@router.post(
    "/payment-problems/{problem_id}/reviewed",
    response_model=ProblemOut,
    summary="Mark as looked at, with a note",
)
async def reviewed(
    problem_id: uuid.UUID,
    body: ReviewProblemIn,
    staff: Annotated[Staff, may("payments", "edit")],
    service: OnlinePayments,
) -> ProblemOut:
    return await service.mark_reviewed(problem_id, body.note, staff)


@router.post(
    "/payment-problems/{problem_id}/refund",
    response_model=ProblemOut,
    summary="Send the money back through the payment company",
)
async def refund(
    problem_id: uuid.UUID,
    staff: Annotated[Staff, may("payments", "approve")],
    service: OnlinePayments,
) -> ProblemOut:
    return await service.refund_problem(problem_id, staff)
