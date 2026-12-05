"""All database queries for support.

Phase: 7
"""

import uuid
from datetime import datetime

from sqlalchemy import func, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.support.models import SupportTicket, TicketMessage, ticket_number_seq


class SupportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def next_number(self) -> int:
        return int(await self.session.scalar(select(ticket_number_seq.next_value())) or 0)

    async def add(self, row: SupportTicket | TicketMessage) -> None:
        self.session.add(row)
        await self.session.flush()

    async def flush(self) -> None:
        await self.session.flush()

    async def ticket(self, number: str, *, lock: bool = False) -> SupportTicket | None:
        query = select(SupportTicket).where(SupportTicket.number == number)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def tickets(
        self,
        *,
        user_id: uuid.UUID | None = None,
        status: str | None = None,
        assigned_to: uuid.UUID | None = None,
        search: str | None = None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[SupportTicket]:
        """Newest first."""
        query = select(SupportTicket)
        if user_id:
            query = query.where(SupportTicket.user_id == user_id)
        if status:
            query = query.where(SupportTicket.status == status)
        if assigned_to:
            query = query.where(SupportTicket.assigned_to == assigned_to)
        if search:
            like = f"%{search.strip()}%"
            query = query.where(
                or_(
                    SupportTicket.number.ilike(like),
                    SupportTicket.phone.like(like),
                    SupportTicket.name.ilike(like),
                    func.coalesce(SupportTicket.order_number, "").ilike(like),
                )
            )
        if after:
            query = query.where(tuple_(SupportTicket.created_at, SupportTicket.id) < tuple_(*after))
        query = query.order_by(SupportTicket.created_at.desc(), SupportTicket.id.desc())
        return list((await self.session.execute(query.limit(limit))).scalars())

    async def messages(self, ticket_id: uuid.UUID) -> list[TicketMessage]:
        query = (
            select(TicketMessage)
            .where(TicketMessage.ticket_id == ticket_id)
            .order_by(TicketMessage.created_at, TicketMessage.id)
        )
        return list((await self.session.execute(query)).scalars())
