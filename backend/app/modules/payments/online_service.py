"""What an online payment means for its order: start, check, pay, expire, reconcile.

Phase: 10

The one rule: a payment counts only when verify(), our own call to the provider, says it is paid and
the amount is exactly the order's total. A returning browser and a callback only make us ask.
Anything else that involves money (a wrong amount, money after a cancel, money twice) goes on the
admin's list and is never accepted by itself.

Provider calls are made before any row is locked. Locks: order row first, then the payment row.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.db_limits import long_job, outside_wait
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.integrations.payments import available_methods, get_payment_provider
from app.integrations.payments.base import PaymentError, PaymentOrder, ProviderStatus
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.orders.schemas import OrderPaymentFacts
from app.modules.orders.service import OrdersService
from app.modules.payments.exceptions import (
    PaymentMethodUnavailable,
    PaymentNotPossible,
    PaymentStartFailed,
    ProblemClosed,
    ProblemNotFound,
)
from app.modules.payments.models import Payment, PaymentProblem
from app.modules.payments.repository import OPEN
from app.modules.payments.schemas import (
    AdminPaymentOut,
    OrderPaymentOut,
    ProblemOut,
    ReconcileOut,
)
from app.modules.payments.service import PaymentsService
from app.modules.sellers.service import SellerAccountsService

logger = logging.getLogger("freya.payments")

EXPIRED_REASON = "Payment was not completed in time"
# How long an unreachable provider may delay the cancellation of an overdue order.
UNREACHABLE_GRACE = timedelta(minutes=45)
RECONCILE_DAYS = 7
RECONCILE_LIMIT = 2000


def require_online(method: str | None = None) -> None:
    """404 payment_method_unavailable while the switch is off or the method is not set up."""
    methods = available_methods()
    if not methods or (method is not None and method not in methods):
        raise PaymentMethodUnavailable


def _after(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    value, last_id = decode_keyset(cursor)
    return datetime.fromisoformat(value), uuid.UUID(last_id)


class OnlinePaymentsService:
    """The only file other modules may import for online payments."""

    def __init__(
        self,
        payments: PaymentsService,
        orders: OrdersService,
        shop_accounts: SellerAccountsService,
        admin: AdminService,
    ) -> None:
        self.payments = payments
        self.repo = payments.repo
        self.orders = orders
        self.shop_accounts = shop_accounts
        self.admin = admin

    # ------------------------------------------------------------------ starting
    @staticmethod
    def _payable(order: OrderPaymentFacts) -> bool:
        return (
            order.payment_method != "cod"
            and order.payment_status == "unpaid"
            and order.status != "cancelled"
            and order.pay_by is not None
            and order.pay_by > datetime.now(UTC)
        )

    async def _start(self, order: OrderPaymentFacts, row: Payment) -> str:
        """Tell the provider about an attempt. Returns where the customer goes to pay."""
        provider = get_payment_provider(row.method)
        site = get_settings().FRONTEND_URL.rstrip("/")
        await outside_wait(self.repo.session)
        try:
            created = await provider.create_payment(
                PaymentOrder(order.number, row.id.hex, order.phone),
                row.amount_poisha,
                f"{site}/order/payment/{order.number}",
            )
        except PaymentError as exc:
            logger.warning("payment start failed", extra={"reason": str(exc)})
            raise PaymentStartFailed from exc
        row.provider = provider.name
        row.provider_payment_id = created.provider_payment_id
        row.redirect_url = created.redirect_url
        await self.repo.flush()
        return created.redirect_url

    async def ensure_started(self, user_id: uuid.UUID, number: str) -> str:
        """Right after placing: the waiting attempt's address, starting it if needed. Calling it
        again gives the same address."""
        require_online()
        order = await self.orders.own_payment_facts(user_id, number, lock=True)
        if not self._payable(order):
            raise PaymentNotPossible
        require_online(order.payment_method)
        row = await self.repo.for_order(order.id, lock=True)
        if row is None or row.status != "pending":
            row = await self.payments.create_online(
                order.id, order.payment_method, order.total_poisha
            )
        if row.redirect_url:
            return row.redirect_url
        return await self._start(order, row)

    async def retry(self, user_id: uuid.UUID, number: str) -> OrderPaymentOut:
        """ "Pay again": a new attempt, unless the money has arrived in the meantime."""
        require_online()
        order = await self.orders.own_payment_facts(user_id, number)
        require_online(order.payment_method if order.payment_method != "cod" else None)
        await self._check_attempts(order.id)
        order = await self.orders.own_payment_facts(user_id, number, lock=True)
        if order.payment_method != "cod" and order.payment_status != "unpaid":
            return await self._state(order)
        if not self._payable(order):
            raise PaymentNotPossible(
                "The time to pay for this order is over. Please order again."
                if order.status == "cancelled" or order.payment_method != "cod"
                else "This order is paid with cash on delivery."
            )
        await self.payments.close_open(order.id, "cancelled")
        row = await self.payments.create_online(order.id, order.payment_method, order.total_poisha)
        url = await self._start(order, row)
        return await self._state(order, redirect_url=url)

    # ------------------------------------------------------------------ asking the provider
    async def _verify(self, row: Payment) -> ProviderStatus | None:
        """What the provider says, or None when it cannot be asked."""
        assert row.provider_payment_id is not None  # noqa: S101
        try:
            return await get_payment_provider(row.method).verify(row.provider_payment_id)
        except PaymentError as exc:
            logger.warning("payment check failed", extra={"reason": str(exc)})
            return None

    async def _check_attempts(self, order_id: uuid.UUID) -> bool:
        """Ask about every attempt that may still be paid. False when one could not be checked."""
        reached = True
        for row in await self.repo.attempts(order_id):
            if row.method == "cod" or not row.provider_payment_id or row.status not in OPEN:
                continue
            result = await self._verify(row)
            if result is None:
                reached = False
            else:
                await self.apply(row.id, order_id, result)
        return reached

    async def knows(self, provider_payment_id: str) -> bool:
        return await self.repo.by_provider_payment_id(provider_payment_id) is not None

    async def confirm(self, provider_payment_id: str) -> str:
        """A callback named a payment: ask the provider and act on the answer."""
        row = await self.repo.by_provider_payment_id(provider_payment_id)
        if row is None:
            return "unknown"
        if row.status not in OPEN:
            return row.status  # already decided: a repeated callback changes nothing
        result = await self._verify(row)
        if result is None:
            raise PaymentStartFailed  # the message is kept as failed; the hold job asks again
        return await self.apply(row.id, row.order_id, result)

    async def apply(
        self, payment_id: uuid.UUID, order_id: uuid.UUID, result: ProviderStatus
    ) -> str:
        """The verified answer about one attempt. Returns the attempt's status."""
        order = await self.orders.payment_facts(order_id, lock=True)
        row = await self.repo.by_id(payment_id, lock=True)
        if row is None:
            return "unknown"
        if row.status not in OPEN:
            return row.status
        if result.state != "paid":
            if result.state in ("failed", "cancelled") and row.status == "pending":
                row.status = result.state
                await self.repo.flush()
            return row.status
        row.provider_ref = result.reference or None
        row.paid_poisha = result.amount_poisha or 0
        row.paid_at = datetime.now(UTC)
        problem = None
        if row.paid_poisha != order.total_poisha or row.paid_poisha != row.amount_poisha:
            problem = ("amount_mismatch", "The amount paid is not the order's total.")
        elif order.status == "cancelled":
            problem = ("paid_after_cancel", "Paid after the order was cancelled.")
        elif order.payment_status != "unpaid":
            problem = ("paid_twice", "The order was already paid: this is a second payment.")
        if problem:
            row.status = "review"
            await self.repo.flush()
            await self.payments.add_problem(
                problem[0],
                row.provider_payment_id or str(row.id),
                problem[1],
                payment=row,
                expected_poisha=order.total_poisha,
                actual_poisha=row.paid_poisha,
                refund_poisha=row.paid_poisha or None,
            )
            return row.status
        row.status = "paid"
        await self.repo.flush()
        await self.payments.close_open(order.id, "cancelled")
        for parcel in await self.orders.mark_paid_online(order.id):
            await self.shop_accounts.notify_new_order(
                parcel.seller_id, parcel.number, parcel.amount_poisha, paid_online=True
            )
        return row.status

    # ------------------------------------------------------------------ the customer's view
    async def _state(
        self, order: OrderPaymentFacts, *, redirect_url: str | None = None
    ) -> OrderPaymentOut:
        order = await self.orders.payment_facts(order.id)
        attempts = await self.repo.attempts(order.id)
        review = any(a.status == "review" and a.refunded_poisha == 0 for a in attempts)
        if order.payment_status != "unpaid":
            state = "paid"
        elif review:
            state = "review"
        elif order.status == "cancelled":
            state = "closed"
        else:
            state = "waiting"
        return OrderPaymentOut(
            order_number=order.number,
            method=order.payment_method,
            state=state,
            last_attempt=attempts[-1].status if attempts else None,
            total_display=format_tk(order.total_poisha),
            can_pay=self._payable(order),
            pay_by=order.pay_by if order.payment_status == "unpaid" else None,
            redirect_url=redirect_url,
        )

    async def check_return(self, user_id: uuid.UUID, number: str) -> OrderPaymentOut:
        """The customer's browser came back. Whatever it says, we ask the provider."""
        require_online()
        order = await self.orders.own_payment_facts(user_id, number)
        if order.payment_method == "cod":
            raise PaymentNotPossible("This order is paid with cash on delivery.")
        await self._check_attempts(order.id)
        return await self._state(order)

    # ------------------------------------------------------------------ the hold runs out
    async def overdue_order_ids(self) -> list[uuid.UUID]:
        return await self.orders.unpaid_overdue_ids(datetime.now(UTC))

    async def expire_order(self, order_id: uuid.UUID) -> bool:
        """Cancel an overdue unpaid order, after one last look at the provider."""
        order = await self.orders.payment_facts(order_id)
        if order.payment_status != "unpaid" or order.status == "cancelled":
            return False
        if order.pay_by is None or order.pay_by > datetime.now(UTC):
            return False
        reached = await self._check_attempts(order_id)
        order = await self.orders.payment_facts(order_id, lock=True)
        if order.payment_status != "unpaid" or order.status == "cancelled":
            return False
        assert order.pay_by is not None  # noqa: S101
        if not reached and datetime.now(UTC) < order.pay_by + UNREACHABLE_GRACE:
            return False  # the money may be there: ask again in a minute
        await self.payments.close_open(order_id, "expired")
        return await self.orders.cancel_unpaid(order_id, EXPIRED_REASON)

    # ------------------------------------------------------------------ reconciliation
    async def reconcile(self, staff: Staff | None = None) -> ReconcileOut:
        """Compare our books with the provider's and list every difference. `staff`: an admin
        pressed the button (audited); without it this is the daily job."""
        await long_job(self.repo.session, "payments.reconcile")
        await outside_wait(self.repo.session)
        since = datetime.now(UTC) - timedelta(days=RECONCILE_DAYS)
        checked = unreachable = new = 0
        rows = await self.repo.started_since(since, RECONCILE_LIMIT)
        methods = {row.method for row in rows} | set(available_methods())
        for row in rows:
            result = await self._verify(row)
            if result is None:
                unreachable += 1
                continue
            checked += 1
            new += await self._compare(row.id, result)
        seen: set[str] = set()
        for method in sorted(methods):
            provider = get_payment_provider(method)
            if provider.name in seen:
                continue
            seen.add(provider.name)
            try:
                listed = await provider.list_payments(since)
            except PaymentError:
                unreachable += 1
                continue
            for record in listed or []:
                if record.status.state == "paid" and not await self.knows(
                    record.provider_payment_id
                ):
                    new += await self.payments.add_problem(
                        "unknown_payment",
                        record.provider_payment_id,
                        "The payment company shows a payment we have no record of.",
                        provider_payment_id=record.provider_payment_id,
                        actual_poisha=record.status.amount_poisha,
                    )
        summary = ReconcileOut(checked=checked, unreachable=unreachable, new_problems=new)
        if staff is not None:
            await self.admin.record_audit(
                action="payment.reconcile",
                entity_type="payments",
                entity_id=None,
                actor_user_id=staff.user_id,
                actor_role=staff.role,
                after=summary.model_dump(),
                ip=staff.ip,
            )
        return summary

    async def _compare(self, payment_id: uuid.UUID, result: ProviderStatus) -> int:
        row = await self.repo.by_id(payment_id)
        assert row is not None and row.provider_payment_id is not None  # noqa: S101
        key = row.provider_payment_id
        found = 0
        if row.status in ("paid", "refunded", "review"):
            if result.state != "paid":
                found += await self.payments.add_problem(
                    "missing_there",
                    key,
                    "We have this as paid, the payment company does not.",
                    payment=row,
                    expected_poisha=row.paid_poisha,
                )
                return found
            if result.amount_poisha != row.paid_poisha:
                found += await self.payments.add_problem(
                    "amount_mismatch",
                    f"books:{key}",
                    "The payment company shows another amount than we recorded.",
                    payment=row,
                    expected_poisha=row.paid_poisha,
                    actual_poisha=result.amount_poisha,
                )
            if result.refunded_poisha is not None and result.refunded_poisha != row.refunded_poisha:
                found += await self.payments.add_problem(
                    "refund_mismatch",
                    f"{key}:{result.refunded_poisha}",
                    "Our refunds and the payment company's refunds differ.",
                    payment=row,
                    expected_poisha=row.refunded_poisha,
                    actual_poisha=result.refunded_poisha,
                )
        elif result.state == "paid":
            order_id = row.order_id
            status = await self.apply(row.id, order_id, result)
            found += await self.payments.add_problem(
                "missing_here",
                key,
                "Paid at the payment company but not recorded here until this check"
                + (" (now accepted)." if status == "paid" else " (held for you to look at)."),
                payment=row,
                actual_poisha=result.amount_poisha,
            )
        return found

    # ------------------------------------------------------------------ admin
    async def admin_payments(
        self, status: str | None, cursor: str | None, limit: int
    ) -> CursorPage[AdminPaymentOut]:
        rows = await self.repo.online_page(status, _after(cursor), limit + 1)
        page, more = rows[:limit], len(rows) > limit
        numbers = await self.orders.order_numbers([r.order_id for r in page])
        return CursorPage(
            items=[
                AdminPaymentOut(
                    id=r.id,
                    order_number=numbers.get(r.order_id, ""),
                    method=r.method,
                    status=r.status,
                    amount_poisha=r.amount_poisha,
                    amount_display=format_tk(r.amount_poisha),
                    paid_poisha=r.paid_poisha,
                    refunded_poisha=r.refunded_poisha,
                    reference=r.provider_ref,
                    provider_payment_id=r.provider_payment_id,
                    created_at=r.created_at,
                    paid_at=r.paid_at,
                )
                for r in page
            ],
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    async def _problem_outs(self, problems: list[PaymentProblem]) -> list[ProblemOut]:
        numbers = await self.orders.order_numbers([p.order_id for p in problems if p.order_id])
        outs = []
        for p in problems:
            row = await self.repo.by_id(p.payment_id) if p.payment_id else None
            outs.append(
                ProblemOut(
                    id=p.id,
                    kind=p.kind,
                    order_number=numbers.get(p.order_id) if p.order_id else None,
                    method=p.method,
                    provider_payment_id=p.provider_payment_id,
                    expected_poisha=p.expected_poisha,
                    actual_poisha=p.actual_poisha,
                    refund_poisha=p.refund_poisha,
                    detail=p.detail,
                    status=p.status,
                    can_refund=self.payments.can_refund(p, row),
                    note=p.note,
                    refund_reference=p.refund_reference,
                    created_at=p.created_at,
                    reviewed_at=p.reviewed_at,
                )
            )
        return outs

    async def problems(
        self, status: str | None, cursor: str | None, limit: int
    ) -> CursorPage[ProblemOut]:
        rows = await self.repo.problems_page(status, _after(cursor), limit + 1)
        page, more = rows[:limit], len(rows) > limit
        return CursorPage(
            items=await self._problem_outs(page),
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    async def _open_problem(self, problem_id: uuid.UUID) -> PaymentProblem:
        problem = await self.repo.problem(problem_id, lock=True)
        if problem is None:
            raise ProblemNotFound
        if problem.status != "open":
            raise ProblemClosed
        return problem

    async def _close(self, problem: PaymentProblem, staff: Staff, action: str) -> ProblemOut:
        problem.status = "reviewed"
        problem.reviewed_by, problem.reviewed_at = staff.user_id, datetime.now(UTC)
        await self.repo.flush()
        await self.admin.record_audit(
            action=action,
            entity_type="payment_problem",
            entity_id=str(problem.id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before={"status": "open"},
            after={
                "kind": problem.kind,
                "note": problem.note,
                "refund_reference": problem.refund_reference,
                "refund_poisha": problem.refund_poisha,
            },
            ip=staff.ip,
        )
        return (await self._problem_outs([problem]))[0]

    async def mark_reviewed(self, problem_id: uuid.UUID, note: str, staff: Staff) -> ProblemOut:
        problem = await self._open_problem(problem_id)
        problem.note = note
        return await self._close(problem, staff, "payment_problem.review")

    async def refund_problem(self, problem_id: uuid.UUID, staff: Staff) -> ProblemOut:
        """Send the money of a problem back to the customer, through the provider."""
        problem = await self._open_problem(problem_id)
        row = await self.repo.by_id(problem.payment_id, lock=True) if problem.payment_id else None
        if row is None or not self.payments.can_refund(problem, row):
            raise ProblemClosed("There is no money to send back for this problem.")
        assert problem.refund_poisha is not None  # noqa: S101
        problem.refund_reference = await self.payments.send_back(
            row, problem.refund_poisha, f"problem{problem.id.hex}"
        )
        return await self._close(problem, staff, "payment_problem.refund")
