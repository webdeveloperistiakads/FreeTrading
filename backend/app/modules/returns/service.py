"""Business rules for returns; the only place other modules may call.

Phase: 6

Refunds of cash on delivery orders are paid by hand and recorded here. A refund of an order paid
online is sent by the payment company when the admin processes it. Either way:
    pending    an admin decided to refund an item that was delivered and came back
    processed  the money was sent (with its reference): the shop's ledger is charged
    cancelled  it will not be paid
What can be refunded for an item is what the customer paid for it (after any voucher), never the
delivery fee, and never more than once.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core import events
from app.core.idempotency import with_idempotency_key
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.ledger.service import LedgerService
from app.modules.orders.service import OrdersService
from app.modules.payments.service import PaymentsService
from app.modules.returns.exceptions import (
    NotDelivered,
    NotReturned,
    ReferenceNeeded,
    RefundClosed,
    RefundNotFound,
    RefundOfReturn,
    TooMuch,
)
from app.modules.returns.models import Refund
from app.modules.returns.repository import ReturnsRepository
from app.modules.returns.schemas import RefundIn, RefundOut

# Published when a return changes: {"return_id"}. The customer is told by SMS.
RETURN_CHANGED = "return_changed"


class ReturnsService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        repo: ReturnsRepository,
        orders: OrdersService,
        ledger: LedgerService,
        admin: AdminService,
        payments: PaymentsService,
    ) -> None:
        self.repo = repo
        self.orders = orders
        self.ledger = ledger
        self.admin = admin
        self.payments = payments

    async def refund_for_return(
        self,
        *,
        return_request_id: uuid.UUID,
        seller_order_number: str,
        order_item_id: uuid.UUID,
        qty: int,
        method: str,
        reason: str,
        actor: Staff,
    ) -> int:
        """The goods of a return arrived: make the refund of these units and charge the shop at
        once, through the same ledger code as every refund (commission comes back with it). The
        money is still paid by hand, then marked processed. Returns the amount (0: nothing left
        to refund for this item)."""
        item = await self.orders.refund_item(seller_order_number, order_item_id)
        used_qty, used_amount = await self.repo.used_of_item(order_item_id)
        left = item.paid_poisha - used_amount
        qty = min(qty, item.qty - used_qty)
        if qty <= 0 or left <= 0:
            return 0
        amount = left if qty == item.qty - used_qty else item.paid_poisha * qty // item.qty
        amount = min(amount, left)
        row = Refund(
            order_id=item.order_id,
            seller_order_id=item.seller_order_id,
            order_item_id=item.order_item_id,
            qty=qty,
            amount_poisha=amount,
            method=await self._method(item.order_id, method),
            status="pending",
            reason=reason[:300],
            created_by=actor.user_id,
            return_request_id=return_request_id,
        )
        await self.repo.add(row)
        await self._audit(actor, "refund.create", row, None)
        await self._charge(row, actor.user_id)
        return amount

    async def _method(self, order_id: uuid.UUID, wanted: str) -> str:
        """An order paid online is always refunded to where the money came from."""
        paid = await self.payments.get(order_id)
        return paid.method if paid is not None and paid.method != "cod" else wanted

    async def _charge(self, row: Refund, user_id: uuid.UUID) -> None:
        """The one way a refund reaches the shop's ledger (written once per refund)."""
        parcel = await self.orders.parcel_money(row.seller_order_id)
        assert parcel is not None  # noqa: S101  (a foreign key)
        # the sale must be on the books before it can be taken back
        await self.ledger.record_delivery(row.seller_order_id)
        request = None
        if row.return_request_id is not None:
            request = await self.repo.request_by_id(row.return_request_id)
        await self.ledger.record_refund(
            parcel.seller_id,
            row.seller_order_id,
            row.id,
            row.amount_poisha,
            f"Refund on order {parcel.number}: {row.reason}",
            user_id,
            request.number if request else None,
        )

    async def create(self, data: RefundIn, staff: Staff, key: str) -> RefundOut:
        """The same Idempotency-Key returns the first answer and makes one refund."""

        async def action() -> tuple[int, dict[str, Any]]:
            return 201, (await self._create(data, staff)).model_dump(mode="json")

        _, body = await with_idempotency_key(
            self.repo.session,
            key=key,
            user_id=staff.user_id,
            request_payload={"refund": data.model_dump(mode="json")},
            action=action,
        )
        return RefundOut.model_validate(body)

    async def _create(self, data: RefundIn, staff: Staff) -> RefundOut:
        # the order row is locked: two refunds of one item cannot pass the limit together
        item = await self.orders.refund_item(data.seller_order_number, data.order_item_id)
        if item.status != "delivered":
            raise NotDelivered
        if not data.item_returned:
            raise NotReturned
        used_qty, used_amount = await self.repo.used_of_item(item.order_item_id)
        qty_left = item.qty - used_qty
        # the paid price of the units asked for, and never more than what is left of the item
        share = item.paid_poisha * data.qty // item.qty
        if data.qty == qty_left:  # the last units take the rounding remainder
            share = item.paid_poisha - used_amount
        amount_left = min(share, item.paid_poisha - used_amount)
        if data.qty > qty_left or data.amount_poisha > amount_left:
            raise TooMuch(max(0, qty_left), max(0, amount_left))
        row = Refund(
            order_id=item.order_id,
            seller_order_id=item.seller_order_id,
            order_item_id=item.order_item_id,
            qty=data.qty,
            amount_poisha=data.amount_poisha,
            method=await self._method(item.order_id, data.method),
            status="pending",
            reason=data.reason,
            created_by=staff.user_id,
        )
        await self.repo.add(row)
        await self._audit(staff, "refund.create", row, None)
        return (await self._outs([row]))[0]

    async def process(self, refund_id: uuid.UUID, reference: str | None, staff: Staff) -> RefundOut:
        row = await self._pending(refund_id)
        label = (await self.orders.item_labels([row.order_item_id]))[row.order_item_id]
        if label.paid_online:
            # nothing is recorded unless the payment company sent the money; the refund id lets
            # it recognise a repeat
            reference = await self.payments.refund_order(
                row.order_id, row.amount_poisha, f"refund{row.id.hex}"
            )
        elif reference is None:
            raise ReferenceNeeded
        row.status, row.reference = "processed", reference
        row.processed_by, row.processed_at = staff.user_id, datetime.now(UTC)
        await self.repo.flush()
        await self._charge(row, staff.user_id)
        await self._settle_return(row)
        await self._audit(staff, "refund.process", row, "pending")
        return (await self._outs([row]))[0]

    async def cancel(self, refund_id: uuid.UUID, reason: str, staff: Staff) -> RefundOut:
        row = await self._pending(refund_id)
        if row.return_request_id is not None:
            raise RefundOfReturn
        row.status = "cancelled"
        row.processed_by, row.processed_at = staff.user_id, datetime.now(UTC)
        await self.repo.flush()
        await self._audit(staff, "refund.cancel", row, "pending", reason)
        return (await self._outs([row]))[0]

    async def get(self, refund_id: uuid.UUID) -> RefundOut:
        row = await self.repo.get(refund_id)
        if row is None:
            raise RefundNotFound
        return (await self._outs([row]))[0]

    async def page(
        self, status: str | None, cursor: str | None, limit: int
    ) -> CursorPage[RefundOut]:
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.page(status, after, limit + 1)
        page = rows[:limit]
        more = len(rows) > limit
        return CursorPage(
            items=await self._outs(page),
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    async def refunded_parcel_ids(self) -> set[uuid.UUID]:
        return await self.repo.refunded_parcels()

    async def _settle_return(self, row: Refund) -> None:
        """When every refund of a return is paid, the return is refunded."""
        if row.return_request_id is None:
            return
        request = await self.repo.request_by_id(row.return_request_id, lock=True)
        refunds = await self.repo.refunds_of([row.return_request_id])
        if request is not None and all(r.status == "processed" for r in refunds):
            request.status = "refunded"
            await self.repo.flush()
            await events.publish(RETURN_CHANGED, {"return_id": str(request.id)})

    async def _pending(self, refund_id: uuid.UUID) -> Refund:
        row = await self.repo.get(refund_id, lock=True)
        if row is None:
            raise RefundNotFound
        if row.status != "pending":
            raise RefundClosed(row.status)
        return row

    async def _outs(self, rows: list[Refund]) -> list[RefundOut]:
        labels = await self.orders.item_labels([r.order_item_id for r in rows])
        out = []
        for r in rows:
            label = labels[r.order_item_id]
            out.append(
                RefundOut(
                    id=r.id,
                    order_number=label.order_number,
                    seller_order_number=label.seller_order_number,
                    seller_id=label.seller_id,
                    order_item_id=r.order_item_id,
                    item_name=label.name,
                    qty=r.qty,
                    amount_poisha=r.amount_poisha,
                    amount_display=format_tk(r.amount_poisha),
                    method=r.method,
                    status=r.status,
                    reason=r.reason,
                    reference=r.reference,
                    created_at=r.created_at,
                    processed_at=r.processed_at,
                    paid_online=label.paid_online,
                )
            )
        return out

    async def _audit(
        self,
        staff: Staff,
        action: str,
        row: Refund,
        before: str | None,
        reason: str | None = None,
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type="refund",
            entity_id=str(row.id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before={"status": before} if before else None,
            after={
                "status": row.status,
                "amount_poisha": row.amount_poisha,
                "reference": row.reference,
                "reason": reason or row.reason,
            },
            ip=staff.ip,
        )
