"""Business rule tests for pharmacy.

Phase: 7
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.private_files import InvalidFile
from app.integrations.storage import get_storage
from app.modules.pharmacy import service as module
from app.modules.pharmacy.dependencies import build_pharmacy_service
from app.modules.pharmacy.events import register_event_handlers
from app.modules.pharmacy.exceptions import (
    AlreadyDecided,
    InvalidExpiry,
    PrescriptionNotFound,
    TooManyWaiting,
)
from app.modules.pharmacy.schemas import ApproveIn, PrescriptionIn, UploadIn
from tests.factories import create_user
from tests.factories.money import staff
from tests.factories.phase7 import PDF, phone_of, picture, put
from tests.factories.seller import one

NOW = datetime(2026, 3, 10, 6, 0, tzinfo=UTC)
TODAY = date(2026, 3, 10)


@pytest.fixture(autouse=True)
def frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "utcnow", lambda: NOW)


async def sent(session: AsyncSession, user_id: uuid.UUID, pages: int = 1) -> uuid.UUID:
    service = build_pharmacy_service(session)
    keys = []
    for _ in range(pages):
        link = await service.upload_url(
            user_id, UploadIn(content_type="image/jpeg", size_bytes=1000)
        )
        keys.append(await put(link.key))
    made = await service.submit(
        user_id,
        PrescriptionIn(file_key=keys[0], extra_file_keys=keys[1:], patient_name="Rahima Begum"),
    )
    return made.id


async def test_a_file_is_checked_by_content_and_moved(db_session: AsyncSession) -> None:
    user = (await create_user(db_session)).id
    service = build_pharmacy_service(db_session)
    link = await service.upload_url(user, UploadIn(content_type="application/pdf", size_bytes=100))
    assert link.key.startswith(f"private/prescriptions/{user}/new/") and link.max_bytes == 10485760
    await put(link.key, PDF)
    made = await service.submit(user, PrescriptionIn(file_key=link.key, patient_name="Rahima"))
    kept = await one(db_session, "SELECT file_key FROM prescriptions WHERE id = :i", i=made.id)
    assert kept.startswith(f"private/prescriptions/{user}/") and "/new/" not in kept
    # the upload link can no longer change what was accepted
    assert await get_storage().get(link.key) is None and await get_storage().get(kept) == PDF
    assert made.status == "pending" and made.pages == 1


async def test_bad_files_are_refused(db_session: AsyncSession) -> None:
    user = (await create_user(db_session)).id
    stranger = (await create_user(db_session)).id
    service = build_pharmacy_service(db_session)
    ask = UploadIn(content_type="image/png", size_bytes=10)
    wrong = await service.upload_url(user, ask)
    await put(wrong.key, b"MZ not a picture")
    for key in (
        wrong.key,  # wrong content
        (await service.upload_url(user, ask)).key,  # never uploaded
        await put((await service.upload_url(stranger, ask)).key, picture("PNG")),  # not mine
        f"private/prescriptions/{user}/new/../x.png",
    ):
        with pytest.raises(InvalidFile):
            await service.submit(user, PrescriptionIn(file_key=key, patient_name="Rahima"))
    assert await get_storage().get(wrong.key) is None


async def test_only_some_may_wait(db_session: AsyncSession) -> None:
    user = (await create_user(db_session)).id
    for _ in range(module.MAX_WAITING):
        await sent(db_session, user)
    with pytest.raises(TooManyWaiting):
        await sent(db_session, user)


async def test_approval_unlocks_checkout_until_it_ends(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    register_event_handlers()
    user = (await create_user(db_session)).id
    service = build_pharmacy_service(db_session)
    first, second = uuid.uuid4(), uuid.uuid4()
    prescription = await sent(db_session, user, pages=2)
    assert await service.approved_prescriptions(user, [first]) == {}
    pharmacist = await staff(db_session, "pharmacist")
    for bad in (TODAY, TODAY + timedelta(days=366)):
        with pytest.raises(InvalidExpiry):
            await service.approve(prescription, ApproveIn(expires_on=bad), pharmacist)
    with pytest.raises(InvalidExpiry):
        await service.approve(
            prescription,
            ApproveIn(expires_on=TODAY + timedelta(days=9), issued_on=TODAY + timedelta(days=1)),
            pharmacist,
        )
    done = await service.approve(
        prescription,
        ApproveIn(expires_on=TODAY + timedelta(days=30), allowed_product_ids=[first]),
        pharmacist,
    )
    assert done.status == "approved" and len(done.file_urls) == 2
    assert await service.approved_prescriptions(user, [first, second]) == {first: prescription}
    assert sms_outbox[-1][0] == await phone_of(db_session, user)
    assert "approved until 09 Apr 2026" in sms_outbox[-1][1]
    with pytest.raises(AlreadyDecided):
        await service.reject(prescription, "No", pharmacist)
    # the last day still counts, the next one does not
    monkeypatch.setattr(module, "utcnow", lambda: NOW + timedelta(days=30))
    assert await service.approved_prescriptions(user, [first])
    monkeypatch.setattr(module, "utcnow", lambda: NOW + timedelta(days=31))
    assert await service.approved_prescriptions(user, [first]) == {}
    assert (await service.get_mine(user, prescription)).status == "expired"
    assert (await service.expire_and_clean()) == {"expired": 1, "files_removed": 0}


async def test_reject_tells_the_reason_and_is_audited(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    register_event_handlers()
    user = (await create_user(db_session)).id
    service = build_pharmacy_service(db_session)
    prescription = await sent(db_session, user)
    pharmacist = await staff(db_session, "pharmacist")
    await service.staff_get(prescription, pharmacist)
    done = await service.reject(prescription, "The doctor's signature is missing.", pharmacist)
    assert done.status == "rejected" and done.rejection_reason
    assert "The doctor's signature is missing." in sms_outbox[-1][1]
    assert "/medicine" in sms_outbox[-1][1]
    assert await service.approved_prescriptions(user, [uuid.uuid4()]) == {}
    actions = await db_session.execute(
        text("SELECT action FROM audit_logs WHERE entity_id = :i ORDER BY created_at, action"),
        {"i": str(prescription)},
    )
    assert sorted(a for (a,) in actions) == ["prescription.rejected", "prescription.view"]
    history = await one(
        db_session,
        "SELECT decision FROM prescription_reviews WHERE prescription_id = :i",
        i=prescription,
    )
    assert history == "rejected"


async def test_the_queue_is_oldest_first_and_private(db_session: AsyncSession) -> None:
    user = (await create_user(db_session, name="Rahim Uddin")).id
    other = (await create_user(db_session)).id
    service = build_pharmacy_service(db_session)
    ids = [await sent(db_session, user) for _ in range(3)]
    page = await service.queue("pending", None, 2)
    assert [r.id for r in page.items] == ids[:2] and page.items[0].customer_name == "Rahim Uddin"
    rest = await service.queue("pending", page.next_cursor, 2)
    assert [r.id for r in rest.items] == ids[2:] and rest.next_cursor is None
    mine = await service.mine(user, None, 2)
    assert [r.id for r in mine.items] == ids[::-1][:2]
    assert [r.id for r in (await service.mine(user, mine.next_cursor, 2)).items] == ids[:1]
    with pytest.raises(PrescriptionNotFound):
        await service.get_mine(other, ids[0])
    with pytest.raises(PrescriptionNotFound):
        await service.staff_get(uuid.uuid4(), await staff(db_session))
    url = (await service.get_mine(user, ids[0])).file_urls[0]
    assert "expires=300" in url


async def test_files_are_removed_two_years_after_the_end(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = (await create_user(db_session)).id
    service = build_pharmacy_service(db_session)
    pharmacist = await staff(db_session, "pharmacist")
    approved = await sent(db_session, user)
    rejected = await sent(db_session, user)
    await service.approve(approved, ApproveIn(expires_on=TODAY + timedelta(days=10)), pharmacist)
    await service.reject(rejected, "Unreadable", pharmacist)
    key = await one(db_session, "SELECT file_key FROM prescriptions WHERE id = :i", i=approved)
    # one day short of two years: kept
    monkeypatch.setattr(module, "utcnow", lambda: NOW + timedelta(days=729))
    assert (await service.expire_and_clean())["files_removed"] == 0
    monkeypatch.setattr(module, "utcnow", lambda: NOW + timedelta(days=741))
    assert (await service.expire_and_clean())["files_removed"] == 2
    assert await get_storage().get(key) is None
    detail = await service.get_mine(user, approved)
    assert detail.file_urls == [] and detail.status == "expired"
    assert (await service.expire_and_clean())["files_removed"] == 0


async def test_the_daily_task_runs(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.workers.tasks import pharmacy as tasks

    @asynccontextmanager
    async def in_this_test() -> AsyncIterator[AsyncSession]:
        yield db_session
        await db_session.flush()

    monkeypatch.setattr(tasks, "task_session", in_this_test)
    assert await tasks.run_cleanup() == {"expired": 0, "files_removed": 0}
