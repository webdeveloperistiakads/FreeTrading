"""All database queries for invoices.

Phase: 4
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.invoices.models import Invoice, invoice_number_seq


class InvoicesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def next_number(self) -> int:
        return int(await self.session.scalar(select(invoice_number_seq.next_value())) or 0)

    async def add(self, invoice: Invoice) -> Invoice:
        self.session.add(invoice)
        await self.session.flush()
        return invoice

    async def for_order(self, order_id: uuid.UUID, *, lock: bool = False) -> Invoice | None:
        query = select(Invoice).where(Invoice.order_id == order_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)  # others may have changed it
        return (await self.session.execute(query)).scalar_one_or_none()

    async def numbers_for(self, order_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not order_ids:
            return {}
        result = await self.session.execute(
            select(Invoice.order_id, Invoice.number).where(Invoice.order_id.in_(order_ids))
        )
        return {order_id: number for order_id, number in result.all()}

    async def flush(self) -> None:
        await self.session.flush()
