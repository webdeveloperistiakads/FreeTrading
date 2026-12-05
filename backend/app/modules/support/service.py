"""Business rules for support; the only place other modules may call.

Phase: 7

The Contact form opens a ticket (anyone may). Logged in people read and answer their own tickets
on the site; guests are answered by SMS or email. Every staff action is written to the audit log.
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.core import events
from app.core.company import get_company
from app.core.config import get_settings
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.permissions import Role
from app.core.private_files import PICTURES, FileLink, accept_upload, signed_link, upload_link
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.support.exceptions import LoginToAttach, NotStaff, TicketClosed, TicketNotFound
from app.modules.support.models import SupportTicket, TicketMessage
from app.modules.support.repository import SupportRepository
from app.modules.support.schemas import (
    ATTACHMENT_MAX_BYTES,
    AttachmentIn,
    MessageIn,
    MessageOut,
    StaffMember,
    StaffTicketOut,
    StaffTicketThread,
    TicketCreated,
    TicketIn,
    TicketOut,
    TicketThread,
)
from app.modules.users.service import UsersService

# Published when staff answered: {"channel", "to", "subject", "text"}.
TICKET_ANSWERED = "ticket_answered"
# Never given to a real ticket (numbers start at 1001): what a robot is told.
HONEYPOT_NUMBER = "FT-T-1000"
SMS_PART = 300


class SupportService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: SupportRepository, users: UsersService, admin: AdminService) -> None:
        self.repo = repo
        self.users = users
        self.admin = admin

    # ------------------------------------------------------------------ the customer
    @staticmethod
    def _prefix(user_id: uuid.UUID) -> str:
        return f"private/support/{user_id}/"

    async def upload_url(self, user_id: uuid.UUID, data: AttachmentIn) -> FileLink:
        return await upload_link(
            self._prefix(user_id),
            data.content_type,
            data.size_bytes,
            ATTACHMENT_MAX_BYTES,
            PICTURES,
        )

    async def _accept(self, user_id: uuid.UUID | None, keys: list[str]) -> list[str]:
        if not keys:
            return []
        if user_id is None:
            raise LoginToAttach
        return [
            await accept_upload(self._prefix(user_id), key, ATTACHMENT_MAX_BYTES)
            for key in dict.fromkeys(keys)
        ]

    async def open_ticket(self, user_id: uuid.UUID | None, data: TicketIn) -> TicketCreated:
        if data.website.strip():
            return TicketCreated(number=HONEYPOT_NUMBER)
        attachments = await self._accept(user_id, data.attachment_keys)
        email = data.email
        if email is None and user_id is not None:
            user = await self.users.get_user(user_id)
            email = user.email if user else None
        ticket = SupportTicket(
            id=uuid.uuid4(),
            number=f"FT-T-{await self.repo.next_number()}",
            user_id=user_id,
            name=data.name,
            phone=data.phone,
            email=email,
            topic=data.topic,
            order_number=(data.order_number or "").strip().upper() or None,
            message=data.message,
            reply_by=data.reply_by,
            status="open",
        )
        await self.repo.add(ticket)
        await self.repo.add(
            TicketMessage(
                ticket_id=ticket.id,
                author_type="customer",
                author_id=user_id,
                body=data.message,
                attachment_keys=attachments,
            )
        )
        return TicketCreated(number=ticket.number)

    async def mine(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> CursorPage[TicketOut]:
        rows = await self.repo.tickets(user_id=user_id, after=self._after(cursor), limit=limit + 1)
        return CursorPage(
            items=[self._out(t) for t in rows[:limit]], next_cursor=self._next(rows, limit)
        )

    async def _own(self, user_id: uuid.UUID, number: str, *, lock: bool = False) -> SupportTicket:
        ticket = await self._require(number, lock=lock)
        if ticket.user_id != user_id:
            raise TicketNotFound
        return ticket

    async def thread(self, user_id: uuid.UUID, number: str) -> TicketThread:
        ticket = await self._own(user_id, number)
        return TicketThread(ticket=self._out(ticket), messages=await self._messages(ticket))

    async def customer_reply(
        self, user_id: uuid.UUID, number: str, data: MessageIn
    ) -> TicketThread:
        ticket = await self._own(user_id, number, lock=True)
        if ticket.status == "closed":
            raise TicketClosed
        await self.repo.add(
            TicketMessage(
                ticket_id=ticket.id,
                author_type="customer",
                author_id=user_id,
                body=data.body,
                attachment_keys=await self._accept(user_id, data.attachment_keys),
            )
        )
        await self._touch(ticket, "open")
        return TicketThread(ticket=self._out(ticket), messages=await self._messages(ticket))

    # ------------------------------------------------------------------ staff
    async def staff_list(
        self,
        status: str | None,
        assigned_to: uuid.UUID | None,
        search: str | None,
        cursor: str | None,
        limit: int,
    ) -> CursorPage[StaffTicketOut]:
        rows = await self.repo.tickets(
            status=status,
            assigned_to=assigned_to,
            search=search,
            after=self._after(cursor),
            limit=limit + 1,
        )
        return CursorPage(
            items=await self._staff_outs(rows[:limit]), next_cursor=self._next(rows, limit)
        )

    async def staff_members(self) -> list[StaffMember]:
        ids = list(
            {
                *await self.users.ids_with_role(Role.SUPPORT),
                *await self.users.ids_with_role(Role.ADMIN),
            }
        )
        names = await self.users.names(ids)
        return sorted(
            (StaffMember(id=i, name=names.get(i, "")) for i in ids),
            key=lambda m: (m.name.lower(), str(m.id)),
        )

    async def staff_thread(self, number: str) -> StaffTicketThread:
        ticket = await self._require(number)
        return await self._staff_thread(ticket)

    async def staff_reply(self, number: str, body: str, staff: Staff) -> StaffTicketThread:
        ticket = await self._require(number, lock=True)
        if ticket.status == "closed":
            raise TicketClosed
        await self.repo.add(
            TicketMessage(
                ticket_id=ticket.id,
                author_type="staff",
                author_id=staff.user_id,
                body=body,
                attachment_keys=[],
            )
        )
        if ticket.assigned_to is None:
            ticket.assigned_to = staff.user_id
        await self._touch(ticket, "waiting_customer")
        await self._audit(staff, "ticket.reply", ticket, {})
        await self._tell(ticket, body)
        return await self._staff_thread(ticket)

    async def assign(
        self, number: str, assignee_id: uuid.UUID | None, staff: Staff
    ) -> StaffTicketThread:
        ticket = await self._require(number, lock=True)
        if assignee_id and assignee_id not in {m.id for m in await self.staff_members()}:
            raise NotStaff
        ticket.assigned_to = assignee_id
        await self._touch(ticket, ticket.status)
        await self._audit(staff, "ticket.assign", ticket, {"assigned_to": str(assignee_id or "")})
        return await self._staff_thread(ticket)

    async def set_status(self, number: str, status: str, staff: Staff) -> StaffTicketThread:
        ticket = await self._require(number, lock=True)
        await self._touch(ticket, status)
        await self._audit(staff, "ticket.status", ticket, {"status": status})
        return await self._staff_thread(ticket)

    # ------------------------------------------------------------------ inside
    async def _require(self, number: str, *, lock: bool = False) -> SupportTicket:
        ticket = await self.repo.ticket(number.strip().upper(), lock=lock)
        if ticket is None:
            raise TicketNotFound
        return ticket

    async def _touch(self, ticket: SupportTicket, status: str) -> None:
        now = datetime.now(UTC)
        # Strictly later than before: two changes within one clock tick would leave the value
        # "unchanged", the database would set it instead, and reading it back would fail.
        if ticket.updated_at is not None:
            now = max(now, ticket.updated_at + timedelta(microseconds=1))
        ticket.status, ticket.updated_at = status, now
        await self.repo.flush()

    async def _tell(self, ticket: SupportTicket, body: str) -> None:
        """Email when the person asked for it and gave an address, otherwise SMS."""
        site = get_settings()
        where = f" Reply here: {site.site_link('/account/support')}" if ticket.user_id else ""
        company = get_company()
        # the company's own contacts, each only when it is set
        signature = "\n".join(
            line
            for line in (
                company.name,
                company.COMPANY_HOTLINE,
                company.COMPANY_SUPPORT_EMAIL,
                company.COMPANY_ADDRESS,
            )
            if line
        )
        if ticket.reply_by == "email" and ticket.email:
            payload = {
                "channel": "email",
                "to": ticket.email,
                "subject": f"{company.name} ticket {ticket.number}",
                "text": f"{body}\n\nTicket {ticket.number}.{where}\n\n{signature}",
            }
        else:
            short = body if len(body) <= SMS_PART else f"{body[: SMS_PART - 3]}..."
            payload = {
                "channel": "sms",
                "to": ticket.phone,
                "subject": "",
                "text": f"{company.name} {ticket.number}: {short}{where}",
            }
        await events.publish(TICKET_ANSWERED, payload)

    async def _audit(
        self, staff: Staff, action: str, ticket: SupportTicket, after: dict[str, object]
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type="ticket",
            entity_id=str(ticket.id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            after={"number": ticket.number, **after},
            ip=staff.ip,
        )

    @staticmethod
    def _after(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
        if not cursor:
            return None
        value, last_id = decode_keyset(cursor)
        return datetime.fromisoformat(value), uuid.UUID(last_id)

    @staticmethod
    def _next(rows: list[SupportTicket], limit: int) -> str | None:
        if len(rows) <= limit:
            return None
        last = rows[limit - 1]
        return encode_keyset(last.created_at.isoformat(), str(last.id))

    @staticmethod
    def _out(ticket: SupportTicket) -> TicketOut:
        return TicketOut.model_validate(ticket, from_attributes=True)

    async def _messages(self, ticket: SupportTicket) -> list[MessageOut]:
        rows = await self.repo.messages(ticket.id)
        names = await self.users.names(list({m.author_id for m in rows if m.author_id}))
        out = []
        for m in rows:
            if m.author_type == "staff":
                author = f"{get_company().name} support"
            else:
                author = names.get(m.author_id, ticket.name) if m.author_id else ticket.name
            out.append(
                MessageOut(
                    id=m.id,
                    author_type=m.author_type,
                    author_name=author,
                    body=m.body,
                    attachment_urls=[
                        await signed_link(key, f"{ticket.number}-file-{n}")
                        for n, key in enumerate(m.attachment_keys, start=1)
                    ],
                    created_at=m.created_at,
                )
            )
        return out

    async def _staff_outs(self, rows: list[SupportTicket]) -> list[StaffTicketOut]:
        names = await self.users.names(list({t.assigned_to for t in rows if t.assigned_to}))
        return [
            StaffTicketOut(
                **self._out(t).model_dump(),
                name=t.name,
                phone=t.phone,
                email=t.email,
                reply_by=t.reply_by,
                registered=t.user_id is not None,
                assigned_to=t.assigned_to,
                assigned_name=names.get(t.assigned_to) if t.assigned_to else None,
            )
            for t in rows
        ]

    async def _staff_thread(self, ticket: SupportTicket) -> StaffTicketThread:
        (out,) = await self._staff_outs([ticket])
        return StaffTicketThread(ticket=out, messages=await self._messages(ticket))
