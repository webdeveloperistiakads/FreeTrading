"""Business rule tests for support.

Phase: 7
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.company import get_company
from app.core.permissions import Role
from app.integrations.storage import get_storage
from app.modules.support.dependencies import build_support_service
from app.modules.support.events import register_event_handlers
from app.modules.support.exceptions import LoginToAttach, NotStaff, TicketClosed, TicketNotFound
from app.modules.support.schemas import AttachmentIn, MessageIn, TicketIn
from tests.factories import create_user
from tests.factories.money import staff
from tests.factories.phase7 import picture, put
from tests.factories.seller import one


def form(**extra: object) -> TicketIn:
    return TicketIn.model_validate(
        {
            "name": "Rahima Begum",
            "phone": "01712345678",
            "topic": "My order",
            "message": "My parcel has not arrived yet.",
            **extra,
        }
    )


async def test_numbers_start_at_1001_and_go_up(db_session: AsyncSession) -> None:
    await db_session.execute(text("ALTER SEQUENCE ticket_number_seq RESTART"))
    service = build_support_service(db_session)
    first = await service.open_ticket(None, form(order_number=" ft-261126-1111 "))
    second = await service.open_ticket(None, form())
    assert (first.number, second.number) == ("FT-T-1001", "FT-T-1002")
    row = (
        await db_session.execute(
            text("SELECT phone, order_number, status FROM support_tickets WHERE number = :n"),
            {"n": first.number},
        )
    ).one()
    assert tuple(row) == ("+8801712345678", "FT-261126-1111", "open")


async def test_a_robot_is_told_nothing(db_session: AsyncSession) -> None:
    service = build_support_service(db_session)
    made = await service.open_ticket(None, form(website="http://spam.example"))
    assert made.number == "FT-T-1000"
    assert await one(db_session, "SELECT count(*) FROM support_tickets") == 0


async def test_photos_are_for_logged_in_people(db_session: AsyncSession) -> None:
    service = build_support_service(db_session)
    user = (await create_user(db_session)).id
    link = await service.upload_url(user, AttachmentIn(content_type="image/jpeg", size_bytes=100))
    await put(link.key, picture())
    with pytest.raises(LoginToAttach):
        await service.open_ticket(None, form(attachment_keys=[link.key]))
    made = await service.open_ticket(user, form(attachment_keys=[link.key]))
    thread = await service.thread(user, made.number)
    assert thread.messages[0].attachment_urls and thread.ticket.status == "open"
    assert await get_storage().get(link.key) is None


async def test_reply_by_sms_and_the_conversation(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    register_event_handlers()
    service = build_support_service(db_session)
    user = (await create_user(db_session, name="Rahima")).id
    stranger = (await create_user(db_session)).id
    agent = await staff(db_session, "support")
    number = (await service.open_ticket(user, form())).number
    answered = await service.staff_reply(number, "It arrives tomorrow.", agent)
    assert answered.ticket.status == "waiting_customer"
    assert answered.ticket.assigned_to == agent.user_id and answered.ticket.assigned_name
    assert sms_outbox[-1][0] == "+8801712345678"
    assert "It arrives tomorrow." in sms_outbox[-1][1] and number in sms_outbox[-1][1]
    assert "/account/support" in sms_outbox[-1][1]
    mine = await service.thread(user, number)
    assert [m.author_name for m in mine.messages] == ["Rahima", "Freya Trading support"]
    again = await service.customer_reply(user, number, MessageIn(body="Thank you"))
    assert again.ticket.status == "open" and len(again.messages) == 3
    with pytest.raises(TicketNotFound):
        await service.thread(stranger, number)
    with pytest.raises(TicketNotFound):
        await service.customer_reply(stranger, number, MessageIn(body="Hello"))
    await service.set_status(number, "closed", agent)
    with pytest.raises(TicketClosed):
        await service.customer_reply(user, number, MessageIn(body="Hello"))
    with pytest.raises(TicketClosed):
        await service.staff_reply(number, "Hello", agent)
    with pytest.raises(TicketNotFound):
        await service.staff_thread("FT-T-999999")


async def test_a_long_reply_is_cut_for_sms(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    register_event_handlers()
    service = build_support_service(db_session)
    number = (await service.open_ticket(None, form())).number
    await service.staff_reply(number, "a" * 900, await staff(db_session, "support"))
    assert sms_outbox[-1][1].endswith("...") and len(sms_outbox[-1][1]) < 340


async def test_reply_by_email_when_asked(
    db_session: AsyncSession,
    sms_outbox: list[tuple[str, str]],
    task_calls: dict[str, list[tuple[object, ...]]],
) -> None:
    register_event_handlers()
    service = build_support_service(db_session)
    number = (await service.open_ticket(None, form(email="r@example.com", reply_by="email"))).number
    await service.staff_reply(number, "Checked.", await staff(db_session, "support"))
    (to, subject, body) = task_calls["email"][-1]
    assert to == "r@example.com" and number in str(subject) and "Checked." in str(body)
    assert sms_outbox == []


async def test_an_email_ends_with_the_company_details_that_are_set(
    db_session: AsyncSession,
    task_calls: dict[str, list[tuple[object, ...]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    register_event_handlers()
    monkeypatch.setenv("COMPANY_NAME", "Example Shop")
    monkeypatch.setenv("COMPANY_HOTLINE", "09600-000000")
    get_company.cache_clear()
    service = build_support_service(db_session)
    number = (await service.open_ticket(None, form(email="r@example.com", reply_by="email"))).number
    await service.staff_reply(number, "Checked.", await staff(db_session, "support"))
    (_, subject, body) = task_calls["email"][-1]
    assert subject == f"Example Shop ticket {number}"
    # the support email and the address are empty, so they have no line
    wanted = f"Ticket {number}.\n\nExample Shop\n09600-000000"
    assert str(body).endswith(wanted)


async def test_the_email_task_sends_safe_html(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.integrations.email.fake import FakeEmailProvider
    from app.workers.tasks.email import deliver_email

    sent: list[tuple[str, str, str, str]] = []

    async def keep(self: object, to: str, subject: str, html: str, text: str) -> None:
        sent.append((to, subject, html, text))

    monkeypatch.setattr(FakeEmailProvider, "send", keep)
    await deliver_email("r@example.com", "Hello", "<b>line</b>\n\nTwo")
    assert sent[0][2] == "<p>&lt;b&gt;line&lt;/b&gt;</p><p>Two</p>"


async def test_staff_list_assign_and_status(db_session: AsyncSession) -> None:
    service = build_support_service(db_session)
    agent = await staff(db_session, "support")
    other = await create_user(db_session, name="Karim", roles=(Role.ADMIN,))
    customer = await create_user(db_session)
    numbers = [(await service.open_ticket(None, form())).number for _ in range(3)]
    page = await service.staff_list(None, None, None, None, 2)
    assert [t.number for t in page.items] == numbers[::-1][:2]
    rest = await service.staff_list(None, None, None, page.next_cursor, 2)
    assert [t.number for t in rest.items] == numbers[:1]
    assert {m.id for m in await service.staff_members()} == {agent.user_id, other.id}
    given = await service.assign(numbers[0], other.id, agent)
    assert given.ticket.assigned_name == "Karim" and not given.ticket.registered
    assert [t.number for t in (await service.staff_list(None, other.id, None, None, 9)).items] == [
        numbers[0]
    ]
    for wrong in (customer.id, uuid.uuid4()):
        with pytest.raises(NotStaff):
            await service.assign(numbers[0], wrong, agent)
    assert (await service.assign(numbers[0], None, agent)).ticket.assigned_to is None
    await service.set_status(numbers[1], "resolved", agent)
    found = await service.staff_list("resolved", None, None, None, 9)
    assert [t.number for t in found.items] == [numbers[1]]
    assert len((await service.staff_list(None, None, numbers[2], None, 9)).items) == 1
    assert await one(db_session, "SELECT count(*) FROM audit_logs WHERE entity_type='ticket'") == 3
