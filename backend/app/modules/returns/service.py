"""Business rules for returns; the only place other modules may call.

Phase: 6

Refunds of cash on delivery orders are paid by hand and recorded here:
    pending    an admin decided to refund an item that was delivered and came back
    processed  the money was sent (with its reference): the shop's ledger is charged
    cancelled  it will not be paid
What can be refunded for an item is what the customer paid for it (after any voucher), never the
delivery fee, and never more than once.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.idempotency import with_idempotency_key
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.ledger.service import LedgerService
from app.modules.orders.service import OrdersService
from app.modules.returns.exceptions import (
    NotDelivered,
    NotReturned,
    RefundClosed,
    RefundNotFound,
    TooMuch,
)
from app.modules.returns.models import Refund
from app.modules.returns.repository import ReturnsRepository
from app.modules.returns.schemas import RefundIn, RefundOut


class ReturnsService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        repo: ReturnsRepository,
        orders: OrdersService,
        ledger: LedgerService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.orders = orders
        self.ledger = ledger
        self.admin = admin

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
            method=data.method,
            status="pending",
            reason=data.reason,
            created_by=staff.user_id,
        )
        await self.repo.add(row)
        await self._audit(staff, "refund.create", row, None)
        return (await self._outs([row]))[0]

    async def process(self, refund_id: uuid.UUID, reference: str, staff: Staff) -> RefundOut:
        row = await self._pending(refund_id)
        row.status, row.reference = "processed", reference
        row.processed_by, row.processed_at = staff.user_id, datetime.now(UTC)
        await self.repo.flush()
        parcel = await self.orders.parcel_money(row.seller_order_id)
        assert parcel is not None  # noqa: S101  (a foreign key)
        # the sale must be on the books before it can be taken back
        await self.ledger.record_delivery(row.seller_order_id)
        await self.ledger.record_refund(
            parcel.seller_id,
            row.seller_order_id,
            row.id,
            row.amount_poisha,
            f"Refund on order {parcel.number}: {row.reason}",
            staff.user_id,
        )
        await self._audit(staff, "refund.process", row, "pending")
        return (await self._outs([row]))[0]

    async def cancel(self, refund_id: uuid.UUID, reason: str, staff: Staff) -> RefundOut:
        row = await self._pending(refund_id)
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
