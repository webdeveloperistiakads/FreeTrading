"""Business rules for ledger; the only place other modules may call.

Phase: 6

The shop's money. All amounts are whole poisha; positive adds to the shop, negative takes away.

When a parcel is delivered:
    sale          + the goods of the parcel (before any voucher: Freya pays for vouchers)
    commission    - the commission fixed when the order was placed
    delivery_fee  - the courier's charge, when Freya's courier account paid it
    adjustment    - the goods money the shop kept itself (its own delivery only)
An order paid online is written the same way. The one difference follows from who holds the money:
a shop that delivered such a parcel itself kept no cash, so instead of taking the goods money back
we add the delivery fee the customer paid to us.
All become available RETURN_WINDOW_DAYS after delivery. Everything else (refund, payout,
subscription fee, correction) counts at once.

A paid refund writes two entries: refund (- the amount) and commission (+ the amount times the
order's commission rate, rounded half up).

Entries are never changed. Every automatic entry has a "ref", so the same cause writes once.
"""

import logging
import re
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.exc import DBAPIError

from app.core.commission import commission_back
from app.core.company import get_company
from app.core.config import get_settings
from app.core.db_limits import BUSY_SQLSTATES, long_job, outside_wait
from app.core.idempotency import with_idempotency_key
from app.core.metrics import timed_payout_run
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.payout_schedule import next_payout_date
from app.integrations.pdf import get_pdf_renderer
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.ledger.exceptions import (
    InvalidPayoutMove,
    PayoutNotFound,
    StatementUnavailable,
    ZeroAdjustment,
)
from app.modules.ledger.models import Payout
from app.modules.ledger.repository import LedgerRepository
from app.modules.ledger.schemas import (
    AdjustmentIn,
    BalanceOut,
    LedgerEntryOut,
    PayoutOut,
    PayoutRunOut,
    SubscriptionOut,
)
from app.modules.ledger.statement import (
    OrderLine,
    OtherLine,
    ReturnLine,
    Statement,
    statement_html,
)
from app.modules.orders.service import OrdersService
from app.modules.sellers.schemas import SellerContext, SubscriptionPeriod
from app.modules.sellers.service import (
    PlansService,
    SellerAccountsService,
    SellersService,
    mask_account,
    require_owner,
    require_permission,
)
from app.modules.shipping.service import ShippingService

logger = logging.getLogger("freya.ledger")

# How far back the safety net looks for delivered parcels without ledger entries.
RECONCILE_DAYS = 120


def commission_back_note(order_number: str, return_number: str | None) -> str:
    note = f"Commission returned on a refund of order {order_number}"
    return f"{note}, return {return_number}" if return_number else note


# The two notes the system writes itself for the refund of a return. Anything else, such as the
# reason an admin typed, is not read as a return number.
_RETURN_NOTES = {
    "refund": re.compile(r"^Refund on order \S+: Return (FT-R-\d+)$"),
    "commission": re.compile(r"^Commission returned on a refund of order \S+, return (FT-R-\d+)$"),
}


def return_number_of(kind: str, note: str | None) -> str | None:
    pattern = _RETURN_NOTES.get(kind)
    found = pattern.match(note) if pattern and note else None
    return found.group(1) if found else None


def _after(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    value, last_id = decode_keyset(cursor)
    return datetime.fromisoformat(value), uuid.UUID(last_id)


class LedgerService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        repo: LedgerRepository,
        orders: OrdersService,
        shipping: ShippingService,
        sellers: SellersService,
        accounts: SellerAccountsService,
        plans: PlansService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.orders = orders
        self.shipping = shipping
        self.sellers = sellers
        self.accounts = accounts
        self.plans = plans
        self.admin = admin

    # ------------------------------------------------------------------ delivery
    async def record_delivery(self, seller_order_id: uuid.UUID) -> bool:
        """Write the entries of one delivered parcel. False when there is nothing to write
        (not delivered, or already written)."""
        parcel = await self.orders.parcel_money(seller_order_id)
        if parcel is None or parcel.delivered_at is None:
            return False
        await self.repo.lock_seller(parcel.seller_id)
        available = parcel.delivered_at + timedelta(days=get_settings().RETURN_WINDOW_DAYS)
        cost = await self.shipping.booking_cost(seller_order_id)
        lines: list[tuple[str, str, int, str]] = [
            ("sale", "sale", parcel.item_total_poisha, f"Order {parcel.number}"),
            (
                "commission",
                "commission",
                -parcel.commission_poisha,
                f"Commission on order {parcel.number}",
            ),
        ]
        if cost is not None and cost.courier == "manual" and parcel.paid_online:
            lines.append(
                (
                    "delivery_paid",
                    "adjustment",
                    parcel.delivery_fee_poisha,
                    f"Order {parcel.number}: paid online, your delivery fee",
                )
            )
        elif cost is not None and cost.courier == "manual":
            lines.append(
                (
                    "cash_kept",
                    "adjustment",
                    -(parcel.item_total_poisha - parcel.discount_poisha),
                    f"Order {parcel.number}: you delivered it and collected the cash yourself",
                )
            )
        elif cost is not None:
            lines.append(
                (
                    "delivery",
                    "delivery_fee",
                    -cost.delivery_charge_poisha,
                    f"Courier charge for order {parcel.number}",
                )
            )
        written = False
        for key, kind, amount, note in lines:
            if amount == 0:
                continue
            added = await self.repo.add_entry(
                seller_id=parcel.seller_id,
                seller_order_id=seller_order_id,
                type=kind,
                amount_poisha=amount,
                available_at=available,
                note=note,
                ref=f"{key}:{seller_order_id}",
            )
            written = written or added
        return written

    async def reconcile(self) -> int:
        """Safety net: write the entries of delivered parcels whose task was lost. Each parcel is
        committed on its own, so no shop stays locked while the others are written."""
        since = datetime.now(UTC) - timedelta(days=RECONCILE_DAYS)
        delivered = await self.orders.delivered_parcel_ids(since)
        recorded = await self.repo.sale_recorded(delivered)
        count = 0
        await self.repo.commit()
        for seller_order_id in delivered:
            if seller_order_id in recorded:
                continue
            try:
                if await self.record_delivery(seller_order_id):
                    count += 1
                await self.repo.commit()
            except DBAPIError as exc:
                await self.repo.rollback()
                if getattr(exc.orig, "sqlstate", None) not in BUSY_SQLSTATES:
                    raise
                logger.warning("parcel left for the next run: its shop is busy")
        return count

    # ------------------------------------------------------------------ reading
    async def balance(self, seller_id: uuid.UUID) -> BalanceOut:
        now = datetime.now(UTC)
        total, available = await self.repo.sums(seller_id, now)
        settings = get_settings()
        minimum = settings.MIN_PAYOUT_POISHA
        open_orders, on_the_way = await self.orders.open_earnings(seller_id)
        return BalanceOut(
            on_the_way_poisha=on_the_way,
            on_the_way_display=format_tk(on_the_way),
            on_the_way_orders=open_orders,
            payout_weekday=settings.PAYOUT_WEEKDAY,
            next_payout_date=next_payout_date(now, settings.PAYOUT_WEEKDAY, settings.TIMEZONE),
            total_poisha=total,
            total_display=format_tk(total),
            available_poisha=available,
            available_display=format_tk(available),
            pending_poisha=total - available,
            pending_display=format_tk(total - available),
            minimum_payout_poisha=minimum,
            minimum_payout_display=format_tk(minimum),
        )

    async def entries(
        self,
        seller_id: uuid.UUID,
        *,
        kind: str | None = None,
        since: date | None = None,
        until: date | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> CursorPage[LedgerEntryOut]:
        zone = ZoneInfo(get_settings().TIMEZONE)

        def start(day: date) -> datetime:
            return datetime(day.year, day.month, day.day, tzinfo=zone)

        rows = await self.repo.entries(
            seller_id,
            kind=kind,
            since=start(since) if since else None,
            until=start(until + timedelta(days=1)) if until else None,
            after=_after(cursor),
            limit=limit + 1,
        )
        page = rows[:limit]
        numbers = await self.orders.parcel_numbers(
            [r.seller_order_id for r in page if r.seller_order_id]
        )
        now = datetime.now(UTC)
        items = [
            LedgerEntryOut(
                id=r.id,
                type=r.type,
                amount_poisha=r.amount_poisha,
                amount_display=format_tk(r.amount_poisha),
                balance_after_poisha=int(r.balance_after),
                balance_after_display=format_tk(int(r.balance_after)),
                available_at=r.available_at,
                is_available=r.available_at <= now,
                note=r.note,
                order_number=numbers.get(r.seller_order_id),
                return_number=return_number_of(r.type, r.note),
                created_at=r.created_at,
            )
            for r in page
        ]
        more = len(rows) > limit
        return CursorPage(
            items=items,
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    # ---- the shop's own view (staff need the money permission)
    async def seller_balance(self, context: SellerContext) -> BalanceOut:
        require_permission(context, "money")
        return await self.balance(context.seller_id)

    async def seller_entries(
        self,
        context: SellerContext,
        *,
        kind: str | None,
        since: date | None,
        until: date | None,
        cursor: str | None,
        limit: int,
    ) -> CursorPage[LedgerEntryOut]:
        require_permission(context, "money")
        return await self.entries(
            context.seller_id, kind=kind, since=since, until=until, cursor=cursor, limit=limit
        )

    async def seller_payouts(
        self, context: SellerContext, cursor: str | None, limit: int
    ) -> CursorPage[PayoutOut]:
        require_permission(context, "money")
        return await self._payout_page(context.seller_id, None, cursor, limit, full=False)

    # ------------------------------------------------------------------ payout statements
    async def seller_statement(
        self, context: SellerContext, payout_id: uuid.UUID
    ) -> tuple[str, bytes]:
        """(file name, PDF) of one of the shop's own payouts. Another shop's is "not found"."""
        require_permission(context, "money")
        payout = await self.repo.payout(payout_id)
        if payout is None or payout.seller_id != context.seller_id:
            raise PayoutNotFound
        html = statement_html(await self.statement(payout))
        await outside_wait(self.repo.session)  # the PDF engine
        try:
            pdf = await get_pdf_renderer().render(html)
        except Exception as exc:
            logger.exception("a payout statement could not be rendered")
            raise StatementUnavailable from exc
        return f"Freya-Statement-{payout.run_date.isoformat()}-{payout.id.hex[:8]}.pdf", pdf

    async def statement(self, payout: Payout) -> Statement:
        """What one payout was made of, read from the ledger. The ledger does not tie entries to
        a payout, so this is what became payable since the payout before it:

            left from before + orders + returns + other - kept back = the amount paid
        """
        entry = await self.repo.payout_entry(payout.seller_id, payout.id)
        if entry is None:
            raise StatementUnavailable
        previous = await self.repo.payout_entry_before(entry)
        rows = await self.repo.newly_payable(entry, previous)
        carried = await self.repo.left_after(previous) if previous else 0
        parcels = await self.orders.parcels_money(
            list({r.seller_order_id for r in rows if r.seller_order_id})
        )
        orders: dict[uuid.UUID, OrderLine] = {}
        returns: dict[str, ReturnLine] = {}
        other: list[OtherLine] = []
        for r in rows:
            cause, _, source = (r.ref or "").partition(":")
            parcel = parcels.get(r.seller_order_id) if r.seller_order_id else None
            if parcel and cause in ("sale", "commission", "delivery", "cash_kept", "delivery_paid"):
                line = orders.get(parcel.seller_order_id)
                if line is None:
                    line = orders[parcel.seller_order_id] = OrderLine(
                        number=parcel.number,
                        delivered_at=parcel.delivered_at,
                        cash_collected_poisha=None
                        if parcel.paid_online
                        else parcel.cash_collected_poisha,
                        commission_bps=parcel.commission_bps,
                    )
                if cause == "sale":
                    line.goods_poisha += r.amount_poisha
                elif cause == "commission":
                    line.commission_poisha += r.amount_poisha
                else:
                    line.other_poisha += r.amount_poisha
            elif parcel and cause in ("refund", "refund_commission"):
                back = returns.get(source)
                if back is None:
                    back = returns[source] = ReturnLine(order_number=parcel.number, at=r.created_at)
                back.return_number = back.return_number or return_number_of(r.type, r.note)
                if cause == "refund":
                    back.refund_poisha += r.amount_poisha
                else:
                    back.commission_back_poisha += r.amount_poisha
            else:
                other.append(OtherLine(r.created_at, r.note or r.type, r.amount_poisha))
        shop = (await self.sellers.contacts([payout.seller_id]))[payout.seller_id].shop_name
        paid = -entry.amount_poisha
        starts = previous or (rows[0] if rows else entry)
        return Statement(
            shop_name=shop,
            paid_on=payout.run_date,
            period_from=starts.created_at,
            first=previous is None,
            status=payout.status,
            reference=payout.reference,
            method=payout.method,
            account_name=payout.account["account_name"],
            account_number=mask_account(str(payout.account["account_number"])),
            orders=sorted(orders.values(), key=lambda o: o.number),
            returns=list(returns.values()),
            other=other,
            carried_poisha=carried,
            # money available that day but held against amounts still in the return period
            kept_back_poisha=carried + sum(r.amount_poisha for r in rows) - paid,
            total_poisha=paid,
        )

    # ------------------------------------------------------------------ plans
    async def subscribe(self, context: SellerContext, plan_id: uuid.UUID) -> SubscriptionOut:
        """Move to a plan. Its first month is charged to the shop's balance at once."""
        require_owner(context)
        await self.repo.lock_seller(context.seller_id)
        period = await self.plans.subscribe(context.seller_id, plan_id)
        await self._charge_plan(period.subscription_id, context.seller_id, period, context.user.id)
        await self.admin.record_audit(
            action="subscription.start",
            entity_type="seller",
            entity_id=str(context.seller_id),
            actor_user_id=context.user.id,
            actor_role="seller_owner",
            after={"plan_id": str(plan_id), "fee_poisha": period.monthly_fee_poisha},
        )
        return SubscriptionOut(
            plan_id=plan_id,
            plan_name=period.plan_name,
            starts_at=period.starts_at,
            ends_at=period.ends_at,
            status="active",
            fee_charged_poisha=period.monthly_fee_poisha,
            fee_charged_display=format_tk(period.monthly_fee_poisha),
        )

    async def _charge_plan(
        self,
        subscription_id: uuid.UUID,
        seller_id: uuid.UUID,
        period: SubscriptionPeriod,
        user_id: uuid.UUID | None,
    ) -> None:
        fee, starts, name = period.monthly_fee_poisha, period.period_starts_at, period.plan_name
        if fee <= 0:
            return
        await self.repo.add_entry(
            seller_id=seller_id,
            type="subscription_fee",
            amount_poisha=-fee,
            available_at=datetime.now(UTC),
            note=f"{name} plan, month from {starts:%d %b %Y}",
            created_by=user_id,
            ref=f"subscription:{subscription_id}:{starts.isoformat()}",
        )

    async def renew_subscriptions(self) -> int:
        """Daily: start the next month of every plan that ran out, and charge it once."""
        count = 0
        for seller_id in await self.plans.sellers_due_for_renewal():
            await self.repo.lock_seller(seller_id)
            period = await self.plans.renew(seller_id)
            if period is None:
                continue
            await self._charge_plan(period.subscription_id, seller_id, period, None)
            count += 1
        return count

    # ------------------------------------------------------------------ refunds and corrections
    async def record_refund(
        self,
        seller_id: uuid.UUID,
        seller_order_id: uuid.UUID,
        refund_id: uuid.UUID,
        amount_poisha: int,
        note: str,
        user_id: uuid.UUID,
        return_number: str | None = None,
    ) -> None:
        """Take a paid refund from the shop, and give back the commission on that money: Freya
        keeps no commission on money returned to the customer."""
        await self.repo.lock_seller(seller_id)
        now = datetime.now(UTC)
        added = await self.repo.add_entry(
            seller_id=seller_id,
            seller_order_id=seller_order_id,
            type="refund",
            amount_poisha=-amount_poisha,
            available_at=now,
            note=note[:500],
            created_by=user_id,
            ref=f"refund:{refund_id}",
        )
        parcel = await self.orders.parcel_money(seller_order_id)
        if not added or parcel is None:
            return
        # the refund's share of the commission booked on this order; several small refunds can
        # never give back more than was booked (their rounding could otherwise add a poisha)
        left = parcel.commission_poisha - await self.repo.commission_returned(seller_order_id)
        share = commission_back(amount_poisha, parcel.item_total_poisha, parcel.commission_poisha)
        back = min(share, left)
        if back > 0:
            await self.repo.add_entry(
                seller_id=seller_id,
                seller_order_id=seller_order_id,
                type="commission",
                amount_poisha=back,
                available_at=now,
                note=commission_back_note(parcel.number, return_number),
                created_by=user_id,
                ref=f"refund_commission:{refund_id}",
            )

    async def adjust(
        self, seller_id: uuid.UUID, data: AdjustmentIn, staff: Staff, key: str
    ) -> BalanceOut:
        """A correction, written once per Idempotency-Key."""

        async def action() -> tuple[int, dict[str, Any]]:
            return 201, (await self._adjust(seller_id, data, staff)).model_dump(mode="json")

        _, body = await with_idempotency_key(
            self.repo.session,
            key=key,
            user_id=staff.user_id,
            request_payload={"seller": str(seller_id), **data.model_dump(mode="json")},
            action=action,
        )
        return BalanceOut.model_validate(body)

    async def _adjust(self, seller_id: uuid.UUID, data: AdjustmentIn, staff: Staff) -> BalanceOut:
        if data.amount_poisha == 0:
            raise ZeroAdjustment
        await self.sellers.require_exists(seller_id)
        await self.repo.lock_seller(seller_id)
        before = await self.balance(seller_id)
        await self.repo.add_entry(
            seller_id=seller_id,
            type="adjustment",
            amount_poisha=data.amount_poisha,
            available_at=datetime.now(UTC),
            note=data.note,
            created_by=staff.user_id,
        )
        after = await self.balance(seller_id)
        await self._audit(
            staff,
            "ledger.adjust",
            "seller",
            seller_id,
            before={"total_poisha": before.total_poisha},
            after={
                "total_poisha": after.total_poisha,
                "amount_poisha": data.amount_poisha,
                "note": data.note,
            },
        )
        return after

    # ------------------------------------------------------------------ payouts
    async def run_payouts(
        self, staff: Staff | None = None, run_date: date | None = None
    ) -> PayoutRunOut:
        """Make a pending payout for every open shop that is owed at least the minimum and has a
        verified account.

        One short transaction for each shop: it locks only that shop, writes its payout and its
        ledger line, and commits, so refunds and deliveries of other shops never wait for the run.
        A run that stops halfway is finished by running it again: a shop that already has a payout
        for the day is passed over (the database allows only one). A shop that stays busy is tried
        once more at the end, then left for the next run."""
        async with timed_payout_run():
            return await self._run_payouts(staff, run_date)

    async def _run_payouts(self, staff: Staff | None, run_date: date | None) -> PayoutRunOut:
        await long_job(self.repo.session, "payouts.run")
        today = run_date or datetime.now(ZoneInfo(get_settings().TIMEZONE)).date()
        await self.reconcile()
        seller_ids = await self.repo.sellers_with_entries()
        await self.repo.commit()
        # (id, amount): not the rows, which a later rollback would make unreadable
        created: list[tuple[uuid.UUID, int]] = []
        busy: list[uuid.UUID] = []
        try:
            for seller_id in seller_ids:
                if not await self._pay_one(seller_id, today, staff, created):
                    busy.append(seller_id)
            busy = [s for s in busy if not await self._pay_one(s, today, staff, created)]
        except Exception:
            # the shops already paid stay paid: the audit log must say so
            await self.repo.rollback()
            await self._audit_run(staff, today, created, busy, finished=False)
            await self.repo.commit()
            raise
        if busy:
            logger.error("payout run left busy shops for the next run", extra={"shops": len(busy)})
        await self._audit_run(staff, today, created, busy, finished=True)
        total_made = sum(amount for _, amount in created)
        return PayoutRunOut(
            run_date=today,
            created=len(created),
            total_poisha=total_made,
            total_display=format_tk(total_made),
            payout_ids=[payout_id for payout_id, _ in created],
        )

    async def _pay_one(
        self,
        seller_id: uuid.UUID,
        today: date,
        staff: Staff | None,
        created: list[tuple[uuid.UUID, int]],
    ) -> bool:
        """One shop's payout in its own transaction. False: it was busy, nothing was written."""
        try:
            payout = await self._payout_for(seller_id, today, staff)
            made = (payout.id, payout.amount_poisha) if payout is not None else None
            await self.repo.commit()
        except DBAPIError as exc:
            await self.repo.rollback()
            if getattr(exc.orig, "sqlstate", None) not in BUSY_SQLSTATES:
                raise
            return False
        if made is not None:
            created.append(made)
        return True

    async def _payout_for(
        self, seller_id: uuid.UUID, today: date, staff: Staff | None
    ) -> Payout | None:
        await self.repo.lock_seller(seller_id)
        if await self.repo.has_payout_for_run(seller_id, today):
            return None
        account = await self.accounts.payout_target(seller_id)
        if account is None:
            return None
        total, available = await self.repo.sums(seller_id, datetime.now(UTC))
        # never more than the whole balance: money still in the window may be negative
        amount = min(total, available)
        if amount < get_settings().MIN_PAYOUT_POISHA:
            return None
        payout = Payout(
            seller_id=seller_id,
            amount_poisha=amount,
            method=account.type,
            account=account.model_dump(mode="json"),
            status="pending",
            run_date=today,
        )
        await self.repo.add_payout(payout)
        await self.repo.add_entry(
            seller_id=seller_id,
            type="payout",
            amount_poisha=-amount,
            available_at=datetime.now(UTC),
            note=f"Payout of {today:%d %b %Y}",
            created_by=staff.user_id if staff else None,
            ref=f"payout:{payout.id}",
        )
        return payout

    async def _audit_run(
        self,
        staff: Staff | None,
        today: date,
        created: list[tuple[uuid.UUID, int]],
        busy: list[uuid.UUID],
        *,
        finished: bool,
    ) -> None:
        if staff is None:
            return
        after: dict[str, Any] = {
            "run_date": today.isoformat(),
            "created": len(created),
            "total_poisha": sum(amount for _, amount in created),
        }
        if busy:
            after["left_busy"] = len(busy)
        if not finished:
            after["finished"] = False
        await self._audit(staff, "payout.run", "payout_run", None, after=after)

    async def list_payouts(
        self, status: str | None, seller_id: uuid.UUID | None, cursor: str | None, limit: int
    ) -> CursorPage[PayoutOut]:
        return await self._payout_page(seller_id, status, cursor, limit, full=True)

    async def get_payout(self, payout_id: uuid.UUID) -> PayoutOut:
        return (await self._outs([await self._require_payout(payout_id)], full=True))[0]

    async def mark_processing(self, payout_id: uuid.UUID, staff: Staff) -> PayoutOut:
        payout = await self._move(payout_id, "processing", ("pending",))
        return await self._moved(payout, staff, "pending")

    async def mark_paid(self, payout_id: uuid.UUID, reference: str, staff: Staff) -> PayoutOut:
        found = await self._require_payout(payout_id)
        before = found.status
        payout = await self._move(payout_id, "paid", ("pending", "processing"))
        payout.reference, payout.paid_at = reference, datetime.now(UTC)
        out = await self._moved(payout, staff, before)
        await self.accounts.notify_shop(
            payout.seller_id,
            "seller_payout_paid",
            f"{get_company().name}: your payout of {format_tk(payout.amount_poisha)} was sent to your "
            f"{payout.method} account ending {payout.account['account_number'][-4:]}. "
            f"Reference {reference}.",
        )
        return out

    async def mark_failed(self, payout_id: uuid.UUID, reason: str, staff: Staff) -> PayoutOut:
        """The money did not arrive: it goes back to the shop as a correction."""
        found = await self._require_payout(payout_id)
        await self.repo.lock_seller(found.seller_id)
        before = found.status
        payout = await self._move(payout_id, "failed", ("pending", "processing"))
        payout.failure_reason = reason
        await self.repo.add_entry(
            seller_id=payout.seller_id,
            type="adjustment",
            amount_poisha=payout.amount_poisha,
            available_at=datetime.now(UTC),
            note=f"Payout of {payout.run_date:%d %b %Y} failed: {reason}"[:500],
            created_by=staff.user_id,
            ref=f"payout_failed:{payout.id}",
        )
        out = await self._moved(payout, staff, before)
        await self.accounts.notify_shop(
            payout.seller_id,
            "seller_payout_failed",
            f"{get_company().name}: your payout of {format_tk(payout.amount_poisha)} could not be sent: "
            f"{reason[:100]}. The money is back in your balance.",
        )
        return out

    async def _require_payout(self, payout_id: uuid.UUID, *, lock: bool = False) -> Payout:
        payout = await self.repo.payout(payout_id, lock=lock)
        if payout is None:
            raise PayoutNotFound
        return payout

    async def _move(
        self, payout_id: uuid.UUID, status: str, allowed_from: tuple[str, ...]
    ) -> Payout:
        payout = await self._require_payout(payout_id, lock=True)
        if payout.status not in allowed_from:
            raise InvalidPayoutMove(payout.status, status)
        payout.status = status
        return payout

    async def _moved(self, payout: Payout, staff: Staff, before: str) -> PayoutOut:
        payout.processed_by = staff.user_id
        await self.repo.flush()
        await self._audit(
            staff,
            f"payout.{payout.status}",
            "payout",
            payout.id,
            before={"status": before},
            after={
                "status": payout.status,
                "amount_poisha": payout.amount_poisha,
                "reference": payout.reference,
                "reason": payout.failure_reason,
            },
        )
        return (await self._outs([payout], full=True))[0]

    async def _payout_page(
        self,
        seller_id: uuid.UUID | None,
        status: str | None,
        cursor: str | None,
        limit: int,
        *,
        full: bool,
    ) -> CursorPage[PayoutOut]:
        rows = await self.repo.payouts(
            seller_id=seller_id, status=status, after=_after(cursor), limit=limit + 1
        )
        page = rows[:limit]
        more = len(rows) > limit
        return CursorPage(
            items=await self._outs(page, full=full),
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    async def _outs(self, payouts: list[Payout], *, full: bool) -> list[PayoutOut]:
        shops = await self.sellers.contacts([p.seller_id for p in payouts])
        written = await self.repo.refs_present([f"payout:{p.id}" for p in payouts])
        out = []
        for p in payouts:
            number = str(p.account["account_number"])
            out.append(
                PayoutOut(
                    id=p.id,
                    amount_poisha=p.amount_poisha,
                    amount_display=format_tk(p.amount_poisha),
                    method=p.method,
                    account_name=p.account["account_name"],
                    account_number=number if full else mask_account(number),
                    bank_name=p.account.get("bank_name"),
                    branch=p.account.get("branch"),
                    routing_number=p.account.get("routing_number") if full else None,
                    status=p.status,
                    reference=p.reference,
                    failure_reason=p.failure_reason,
                    run_date=p.run_date,
                    paid_at=p.paid_at,
                    created_at=p.created_at,
                    seller_id=p.seller_id,
                    shop_name=shops[p.seller_id].shop_name if p.seller_id in shops else "",
                    has_statement=f"payout:{p.id}" in written,
                )
            )
        return out

    # ------------------------------------------------------------------ reports
    async def commission_between(self, since: datetime, until: datetime) -> int:
        return await self.repo.commission_between(since, until)

    async def export_entries(
        self, since: datetime, until: datetime, limit: int
    ) -> list[list[object]]:
        rows = await self.repo.export_entries(since, until, limit)
        shops = await self.sellers.contacts(list({r.seller_id for r in rows}))
        numbers = await self.orders.parcel_numbers(
            [r.seller_order_id for r in rows if r.seller_order_id]
        )
        return [
            [
                r.created_at.isoformat(),
                shops[r.seller_id].shop_name if r.seller_id in shops else "",
                r.type,
                numbers.get(r.seller_order_id, "") if r.seller_order_id else "",
                r.amount_poisha,
                r.available_at.isoformat(),
                r.note or "",
            ]
            for r in rows
        ]

    async def _audit(
        self,
        staff: Staff,
        action: str,
        entity: str,
        entity_id: uuid.UUID | None,
        *,
        before: dict[str, object] | None = None,
        after: dict[str, object] | None = None,
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type=entity,
            entity_id=str(entity_id) if entity_id else None,
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before=before,
            after=after,
            ip=staff.ip,
        )
