"""Business rule tests for sellers: registration, KYC, payout accounts, team, review."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import events
from app.core.permissions import Role
from app.integrations.storage import get_storage
from app.modules.sellers.dependencies import build_seller_accounts
from app.modules.sellers.exceptions import (
    AlreadySeller,
    CannotRemoveOwner,
    InvalidDocument,
    InvalidPayoutAccount,
    InvalidShopStatus,
    KycIncomplete,
    KycLocked,
    MemberNotFound,
    NotASeller,
    OwnerOnly,
    PayoutAccountNotFound,
    PermissionMissing,
    ShopNotFound,
    UserNotFound,
)
from app.modules.sellers.schemas import (
    KycIn,
    MemberIn,
    PayoutAccountIn,
    Permissions,
    RegisterIn,
    ShopUpdateIn,
)
from app.modules.sellers.service import SellerAccountsService, mask_account, shop_slug
from tests.factories import create_user, next_phone, users_service
from tests.factories.seller import context_of, current_user, staff_context


async def opened(session: AsyncSession, name: str = "Nil Pottery"):  # type: ignore[no-untyped-def]
    """A freshly registered shop: (service, context, owner id)."""
    user = await create_user(session)
    service = build_seller_accounts(session)
    await service.register(current_user(user.id), RegisterIn(shop_name=name, phone="01911222333"))
    return service, await context_of(session, user.id), user.id


async def document(service: SellerAccountsService, context, kind: str, data: bytes) -> str:  # type: ignore[no-untyped-def]
    link = await service.kyc_upload_url(context, kind, len(data))
    await get_storage().put(link.key, data, kind)
    return link.key


async def complete_kyc(service: SellerAccountsService, context) -> KycIn:  # type: ignore[no-untyped-def]
    return KycIn(
        nid_number="12345678901234567",
        trade_licence_number="TL-1",
        nid_front_key=await document(service, context, "image/jpeg", b"\xff\xd8\xffa"),
        nid_back_key=await document(service, context, "image/png", b"\x89PNG\r\n\x1a\nb"),
        trade_licence_key=await document(service, context, "application/pdf", b"%PDF-1"),
    )


def test_small_rules() -> None:
    assert shop_slug("  Nil & Co. ") == "nil-co" and shop_slug("!!!") == "shop"
    assert mask_account("+8801712345678") == "••••5678"


async def test_register_makes_an_owner_and_an_inactive_shop(db_session: AsyncSession) -> None:
    service, context, user_id = await opened(db_session)
    shop = await service.get_shop(context)
    assert shop.status == "pending_kyc" and shop.my_role == "owner"
    assert shop.phone == "+8801911222333" and shop.commission_bps == 1000
    user = await users_service(db_session).get_user(user_id)
    assert user is not None and str(Role.SELLER_OWNER) in user.role_names
    active = await db_session.scalar(
        text("SELECT is_active FROM sellers WHERE id = :i"), {"i": context.seller_id}
    )
    assert active is False  # its products stay hidden
    with pytest.raises(AlreadySeller):
        await service.register(
            current_user(user_id), RegisterIn(shop_name="Two", phone="01911222334")
        )
    other = await create_user(db_session)
    second = await service.register(
        current_user(other.id), RegisterIn(shop_name="Nil Pottery", phone="01911222335")
    )
    assert second.slug.startswith("nil-pottery-")


async def test_a_person_without_a_shop(db_session: AsyncSession) -> None:
    user = await create_user(db_session)
    with pytest.raises(NotASeller):
        await context_of(db_session, user.id)


async def test_profile_changes_are_for_the_owner(db_session: AsyncSession) -> None:
    service, context, _ = await opened(db_session)
    shop = await service.update_shop(
        context, ShopUpdateIn(shop_name="Nil Clay", pickup_area="Uttara", description=None)
    )
    assert (shop.shop_name, shop.pickup_area, shop.description) == ("Nil Clay", "Uttara", "")
    with pytest.raises(OwnerOnly):
        await service.update_shop(staff_context(context, orders=True), ShopUpdateIn())


async def test_kyc_files_are_checked(db_session: AsyncSession) -> None:
    service, context, _ = await opened(db_session)
    with pytest.raises(InvalidDocument):
        await service.kyc_upload_url(context, "image/png", 9 * 1024 * 1024)
    # not uploaded yet
    link = await service.kyc_upload_url(context, "image/jpeg", 10)
    with pytest.raises(InvalidDocument):
        await service.save_kyc(context, KycIn(nid_front_key=link.key))
    # the name says jpg, the content does not
    fake = await document(service, context, "image/jpeg", b"<script>")
    with pytest.raises(InvalidDocument):
        await service.save_kyc(context, KycIn(nid_front_key=fake))
    assert await get_storage().size(fake) is None  # thrown away
    big = await service.kyc_upload_url(context, "application/pdf", 10)
    await get_storage().put(big.key, b"%PDF-" + b"0" * (8 * 1024 * 1024), "application/pdf")
    with pytest.raises(InvalidDocument):
        await service.save_kyc(context, KycIn(trade_licence_key=big.key))
    # another shop's file, and a path trick
    other_service, other, _ = await opened(db_session, "Other Shop")
    theirs = await document(other_service, other, "image/jpeg", b"\xff\xd8\xffa")
    for key in (theirs, f"private/kyc/{context.seller_id}/../x.jpg"):
        with pytest.raises(InvalidDocument):
            await service.save_kyc(context, KycIn(nid_front_key=key))


async def test_kyc_submit_review_and_lock(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    admin = await create_user(db_session, roles=(Role.ADMIN,))
    service, context, _ = await opened(db_session)
    assert (await service.get_kyc(context)).status == "draft"
    with pytest.raises(KycIncomplete) as missing:
        await service.submit_kyc(context)
    assert "nid_number" in missing.value.details["missing"]
    await service.save_kyc(context, await complete_kyc(service, context))
    assert (await service.submit_kyc(context)).status == "in_review"
    note = await db_session.scalar(
        text("SELECT template FROM notifications WHERE user_id = :u"), {"u": admin.id}
    )
    assert note == "admin_kyc_submitted"
    with pytest.raises(KycLocked):
        await service.save_kyc(context, KycIn(tin="1"))
    with pytest.raises(KycLocked):
        await service.submit_kyc(context)

    slug = (await service.get_shop(context)).slug
    await service.review(slug, "rejected", reason="The NID photo is unreadable.")
    shop = await service.get_shop(context)
    assert shop.status == "rejected" and shop.rejection_reason is not None
    assert (await service.get_kyc(context)).status == "rejected"
    await service.save_kyc(context, KycIn(tin="123"))  # a rejected shop may fix and resend
    await service.submit_kyc(context)
    await service.review(slug, "active", reviewer_id=admin.id)
    assert (await service.get_shop(context)).status == "active"
    assert (await service.get_kyc(context)).status == "approved"
    await service.review(slug, "suspended", reason="Complaints")
    with pytest.raises(InvalidShopStatus):
        await service.review(slug, "rejected")
    with pytest.raises(ShopNotFound):
        await service.review("no-such-shop", "active")
    audits = await db_session.scalar(
        text("SELECT count(*) FROM audit_logs WHERE action = 'seller.review'")
    )
    assert audits == 3


async def test_shop_texts_wait_for_the_commit(
    db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    from app.modules.sellers.events import register_event_handlers

    register_event_handlers()
    service, context, _ = await opened(db_session)
    pending = events.start_collecting()
    await service.notify_new_order(context.seller_id, "FT-1-A", 12_000)
    assert sms_outbox == []
    await events.flush(pending)
    ((phone, message),) = sms_outbox
    assert phone == "+8801911222333" and "FT-1-A" in message and "/seller/orders" in message
    assert [n.text for n in await service.list_notifications(context)] == [message]


async def test_payout_accounts(db_session: AsyncSession) -> None:
    service, context, _ = await opened(db_session)
    first = await service.add_payout_account(
        context,
        PayoutAccountIn(type="bkash", account_name="Nil", account_number="01712-345678"),
        ip="10.0.0.2",
    )
    assert first.is_default and first.account_number_masked == "••••5678"
    bank = PayoutAccountIn(
        type="bank",
        account_name="Nil",
        account_number="1234 5678 9012",
        bank_name="City",
        branch="Uttara",
        routing_number="123456789",
        is_default=True,
    )
    second = await service.add_payout_account(context, bank)
    listed = await service.list_payout_accounts(context)
    assert [(a.id, a.is_default) for a in listed] == [(second.id, True), (first.id, False)]
    for bad in (
        PayoutAccountIn(type="nagad", account_name="Nil", account_number="12345678"),
        PayoutAccountIn(type="bank", account_name="Nil", account_number="abcdefgh"),
        PayoutAccountIn(type="bank", account_name="Nil", account_number="123456789"),
    ):
        with pytest.raises(InvalidPayoutAccount):
            await service.add_payout_account(context, bad)
    changed = await service.update_payout_account(
        context,
        first.id,
        PayoutAccountIn(
            type="nagad", account_name="Nil", account_number="01812345679", is_default=True
        ),
    )
    assert changed.type == "nagad" and changed.is_default and not changed.verified
    await service.delete_payout_account(context, first.id)
    assert [a.is_default for a in await service.list_payout_accounts(context)] == [True]
    # money actions are audited, and the full number is never in the log
    rows = (
        await db_session.execute(
            text("SELECT action, ip, after::text FROM audit_logs ORDER BY created_at, action")
        )
    ).all()
    assert {r.action for r in rows} == {
        "payout_account.add",
        "payout_account.change",
        "payout_account.remove",
    }
    assert "01712345678" not in str(rows) and "+8801712345678" not in str(rows)
    other_service, other, _ = await opened(db_session, "Other")
    with pytest.raises(PayoutAccountNotFound):
        await other_service.delete_payout_account(other, second.id)
    with pytest.raises(PayoutAccountNotFound):
        await other_service.update_payout_account(other, second.id, bank)
    with pytest.raises(PermissionMissing):
        await service.list_payout_accounts(staff_context(context, orders=True))
    assert await service.list_payout_accounts(staff_context(context, money=True))


async def test_team(db_session: AsyncSession) -> None:
    service, context, owner_id = await opened(db_session)
    phone = next_phone()
    with pytest.raises(UserNotFound):
        await service.add_member(context, MemberIn(phone=phone))
    person = await create_user(db_session, phone=phone, name="Helper")
    added = await service.add_member(
        context, MemberIn(phone=phone, permissions=Permissions(products=True))
    )
    assert added.role == "staff" and added.permissions.products and not added.permissions.orders
    staff = await context_of(db_session, person.id)
    assert staff.seller_id == context.seller_id and not staff.is_owner
    with pytest.raises(OwnerOnly):
        await service.list_members(staff)
    with pytest.raises(AlreadySeller):
        await service.add_member(context, MemberIn(phone=phone))
    owner_row, staff_row = await service.list_members(context)
    with pytest.raises(CannotRemoveOwner):
        await service.remove_member(context, owner_row.id)
    with pytest.raises(MemberNotFound):
        await service.remove_member(context, uuid.uuid4())
    await service.remove_member(context, staff_row.id)
    user = await users_service(db_session).get_user(person.id)
    assert user is not None and str(Role.SELLER_STAFF) not in user.role_names
    with pytest.raises(NotASeller):
        await context_of(db_session, person.id)
    assert owner_row.user_id == owner_id
