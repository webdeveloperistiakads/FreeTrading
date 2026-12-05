"""Business rule tests for users.

Phase: 2
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.users.exceptions import (
    AddressNotFound,
    EmailTaken,
    PhoneTaken,
    WrongCurrentPassword,
)
from tests.factories import create_user, next_phone, seed_geo, users_service


async def test_find_by_identifier_takes_phone_in_any_form_or_email(
    db_session: AsyncSession,
) -> None:
    service = users_service(db_session)
    user = await create_user(db_session, phone="+8801712345678", email="Rafiq@Example.com")
    for identifier in (
        "01712345678",
        "+8801712345678",
        "8801712345678",
        "017 1234-5678",
        "rafiq@example.com",
        " RAFIQ@example.com ",
    ):
        found = await service.find_by_identifier(identifier)
        assert found is not None and found.id == user.id, identifier
    assert await service.find_by_identifier("01812345678") is None
    assert await service.find_by_identifier("not a phone") is None
    assert await service.find_by_identifier("nobody@example.com") is None


async def test_create_user_rejects_duplicates_and_defaults(db_session: AsyncSession) -> None:
    service = users_service(db_session)
    user = await create_user(db_session, phone="+8801712345678", email="a@example.com")
    assert user.role_names == ["customer"] and user.theme_pref == "dark" and user.status == "active"
    assert user.marketing_sms is False and user.phone_verified_at is not None
    assert user.password_hash and user.password_hash.startswith("$argon2id$")

    with pytest.raises(PhoneTaken):
        await service.create_user(name="Other Person", phone="+8801712345678")
    with pytest.raises(EmailTaken):
        await service.create_user(name="Other Person", phone=next_phone(), email="A@example.com")

    staff = await service.create_user(
        name="Shop Owner", phone=next_phone(), roles=[Role.SELLER_OWNER, Role.SELLER_STAFF]
    )
    assert staff.role_names == ["seller_owner", "seller_staff"]
    nobody = await service.create_user(name="No Password", phone=next_phone())
    assert nobody.password_hash is None and nobody.phone_verified_at is None


async def test_lookups(db_session: AsyncSession) -> None:
    service = users_service(db_session)
    user = await create_user(db_session, email="x@example.com")
    assert (await service.get_user(user.id)) is user
    assert (await service.get_user(uuid.uuid4())) is None
    assert (await service.get_by_phone(str(user.phone))) is user
    assert (await service.get_by_email(" X@example.com ")) is user
    assert await service.get_by_google_sub("sub-1") is None
    await service.link_google(user, "sub-1")
    assert (await service.get_by_google_sub("sub-1")) is user


async def test_password_rules(db_session: AsyncSession) -> None:
    service = users_service(db_session)
    user = await create_user(db_session, password="first-password-1")
    with pytest.raises(WrongCurrentPassword):
        await service.change_password(user, None, "second-password-1")
    with pytest.raises(WrongCurrentPassword):
        await service.change_password(user, "wrong-one-123", "second-password-1")
    await service.change_password(user, "first-password-1", "second-password-1")

    phone_only = await create_user(db_session, password=None, phone_verified=False)
    await service.change_password(phone_only, None, "brand-new-pass-1")  # nothing to confirm
    assert phone_only.password_hash is not None and phone_only.phone_verified_at is not None


async def test_me_updates_and_theme(db_session: AsyncSession) -> None:
    service = users_service(db_session)
    user = await create_user(db_session, phone_verified=False)
    await service.update_me(user, name="Nadia Rahman", email="N@Example.com", marketing_sms=True)
    out = service.me_out(user)
    assert (out.name, out.email, out.marketing_sms) == ("Nadia Rahman", "n@example.com", True)
    assert out.phone_verified is False and out.has_password is True and out.theme_pref == "dark"
    await service.mark_phone_verified(user)
    await service.mark_phone_verified(user)  # twice changes nothing
    assert service.me_out(user).phone_verified is True
    await service.set_theme(user, "system")
    assert service.me_out(user).theme_pref == "system"
    await service.record_login(user)
    assert user.last_login_at is not None


async def test_address_zone_rules_and_missing_address(db_session: AsyncSession) -> None:
    geo = await seed_geo(db_session)
    service = users_service(db_session)
    user = await create_user(db_session)
    inside = await service.locations.is_delivery_inside_dhaka(
        geo.dhaka_district_id, geo.north_id, "x"
    )
    assert inside is True  # the city corporation itself is Inside Dhaka
    by_name = await service.locations.is_delivery_inside_dhaka(
        geo.dhaka_district_id, None, "uttara"
    )
    assert by_name is True  # case does not matter
    savar = await service.locations.is_delivery_inside_dhaka(
        geo.dhaka_district_id, geo.savar_id, "Savar town"
    )
    assert savar is False
    with pytest.raises(AddressNotFound):
        await service.get_address(user.id, uuid.uuid4())
    assert await service.list_addresses(user.id) == []
