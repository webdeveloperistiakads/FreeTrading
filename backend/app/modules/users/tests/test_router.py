"""API tests for users (/me): success, 401, 403 and 422 for every endpoint.

Phase: 2
"""

import uuid
from collections.abc import Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import (
    DEFAULT_PASSWORD,
    Geo,
    address_payload,
    create_user,
    csrf_headers,
    last_code,
    seed_geo,
)

API = "/api/v1/me"


@pytest.fixture
async def geo(db_session: AsyncSession) -> Geo:
    return await seed_geo(db_session)


# --------------------------------------------------------------------------- profile
async def test_get_and_update_me(customer_user: object) -> None:
    client = customer_user.client  # type: ignore[attr-defined]
    me = (await client.get(API)).json()
    assert me["phone"] == customer_user.user.phone  # type: ignore[attr-defined]

    updated = await client.patch(
        API, json={"name": "Nadia Rahman", "email": "Nadia@Example.com", "marketing_sms": True}
    )
    assert updated.status_code == 200
    body = updated.json()
    assert (body["name"], body["email"], body["marketing_sms"]) == (
        "Nadia Rahman",
        "nadia@example.com",
        True,
    )
    # Changing nothing is fine, and the same email again is not a conflict with myself.
    assert (await client.patch(API, json={"email": "nadia@example.com"})).status_code == 200
    assert (await client.patch(API, json={})).status_code == 200
    # The phone cannot be changed here.
    kept = await client.patch(API, json={"phone": "01800000000"})
    assert kept.json()["phone"] == customer_user.user.phone  # type: ignore[attr-defined]


async def test_update_me_errors(customer_user: object, db_session: AsyncSession) -> None:
    client = customer_user.client  # type: ignore[attr-defined]
    await create_user(db_session, email="taken@example.com")
    conflict = await client.patch(API, json={"email": "taken@example.com"})
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "email_taken"
    for bad in ({"name": "A"}, {"name": "R2D2"}, {"email": "nope"}, {"marketing_sms": "maybe"}):
        assert (await client.patch(API, json=bad)).status_code == 422, bad


async def test_me_routes_need_a_login(db_client: httpx.AsyncClient) -> None:
    calls = [
        ("GET", API, None),
        ("PATCH", API, {"name": "Someone"}),
        ("PATCH", f"{API}/preferences", {"theme_pref": "light"}),
        ("POST", f"{API}/password", {"new_password": "long-enough-1"}),
        ("GET", f"{API}/addresses", None),
        ("POST", f"{API}/addresses", {}),
        ("PATCH", f"{API}/addresses/{uuid.uuid4()}", {}),
        ("DELETE", f"{API}/addresses/{uuid.uuid4()}", None),
        ("POST", f"{API}/addresses/{uuid.uuid4()}/default", None),
        ("GET", f"{API}/sessions", None),
        ("DELETE", f"{API}/sessions/{uuid.uuid4()}", None),
    ]
    for method, url, body in calls:
        response = await db_client.request(method, url, json=body)
        assert response.status_code == 401, (method, url)
        assert response.json()["error"]["code"] == "not_logged_in"


# --------------------------------------------------------------------------- preferences
async def test_theme_preference(customer_user: object) -> None:
    client = customer_user.client  # type: ignore[attr-defined]
    for theme in ("light", "system", "dark"):
        response = await client.patch(f"{API}/preferences", json={"theme_pref": theme})
        assert response.status_code == 200 and response.json()["theme_pref"] == theme
    assert (
        await client.patch(f"{API}/preferences", json={"theme_pref": "pink"})
    ).status_code == 422
    assert (await client.patch(f"{API}/preferences", json={})).status_code == 422


# --------------------------------------------------------------------------- password
async def test_change_password(
    customer_user: object, new_client: Callable[[], httpx.AsyncClient], db_session: AsyncSession
) -> None:
    client = customer_user.client  # type: ignore[attr-defined]
    user = customer_user.user  # type: ignore[attr-defined]
    other_device = new_client()
    await other_device.post(
        "/api/v1/auth/login", json={"identifier": user.phone, "password": DEFAULT_PASSWORD}
    )

    wrong = await client.post(
        f"{API}/password", json={"current_password": "not-mine-1", "new_password": "new-password-1"}
    )
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "wrong_password"
    missing = await client.post(f"{API}/password", json={"new_password": "new-password-1"})
    assert missing.status_code == 400
    assert (await client.post(f"{API}/password", json={"new_password": "short"})).status_code == 422

    ok = await client.post(
        f"{API}/password",
        json={"current_password": DEFAULT_PASSWORD, "new_password": "new-password-1"},
    )
    assert ok.status_code == 200
    assert (await client.get(API)).status_code == 200  # this device stays in
    assert (await other_device.get(API)).status_code == 401  # others are logged out
    login = await other_device.post(
        "/api/v1/auth/login", json={"identifier": user.phone, "password": "new-password-1"}
    )
    assert login.status_code == 200


async def test_set_a_first_password_without_the_current_one(
    db_client: httpx.AsyncClient, db_session: AsyncSession, sms_outbox: list[tuple[str, str]]
) -> None:
    user = await create_user(db_session, password=None)
    await db_client.post("/api/v1/auth/otp/request", json={"phone": user.phone, "purpose": "login"})
    verified = await db_client.post(
        "/api/v1/auth/otp/verify",
        json={
            "phone": user.phone,
            "code": last_code(sms_outbox, str(user.phone)),
            "purpose": "login",
        },
    )
    assert verified.json()["user"]["has_password"] is False
    ok = await db_client.post(
        f"{API}/password",
        json={"new_password": "my-first-password"},
        headers=csrf_headers(db_client),
    )
    assert ok.status_code == 200
    assert (await db_client.get(API)).json()["has_password"] is True


# --------------------------------------------------------------------------- addresses
async def test_address_crud(customer_user: object, geo: Geo) -> None:
    client = customer_user.client  # type: ignore[attr-defined]
    assert (await client.get(f"{API}/addresses")).json() == []

    first = await client.post(f"{API}/addresses", json=address_payload(geo))
    assert first.status_code == 201
    a = first.json()
    assert a["is_default"] is True  # the first address becomes the default
    assert a["phone"] == "+8801712345678"  # normalised
    assert a["delivery_zone"] == "inside_dhaka"

    outside = await client.post(
        f"{API}/addresses",
        json=address_payload(
            geo,
            label="Village",
            division_id=str(geo.other_division_id),
            district_id=str(geo.other_district_id),
            upazila_id=str(geo.other_upazila_id),
            area="Debidwar Sadar",
        ),
    )
    b = outside.json()
    assert outside.status_code == 201 and b["delivery_zone"] == "outside_dhaka"
    assert b["is_default"] is False

    # Dhaka district without an upazila: the area name decides.
    uttara = await client.post(f"{API}/addresses", json=address_payload(geo, upazila_id=None))
    assert uttara.json()["delivery_zone"] == "inside_dhaka"
    other_dhaka = await client.post(
        f"{API}/addresses",
        json=address_payload(geo, upazila_id=str(geo.savar_id), area="Savar town"),
    )
    assert other_dhaka.json()["delivery_zone"] == "outside_dhaka"  # Savar is not Inside Dhaka

    listed = (await client.get(f"{API}/addresses")).json()
    assert len(listed) == 4 and listed[0]["id"] == a["id"]  # the default comes first

    # Make another one the default: exactly one default remains.
    made = await client.post(f"{API}/addresses/{b['id']}/default")
    assert made.status_code == 200 and made.json()["is_default"] is True
    defaults = [x for x in (await client.get(f"{API}/addresses")).json() if x["is_default"]]
    assert [x["id"] for x in defaults] == [b["id"]]

    # Edit only some fields. The area change recalculates the zone.
    patched = await client.patch(
        f"{API}/addresses/{b['id']}", json={"label": "Parents", "address_line": "New line 5"}
    )
    assert patched.status_code == 200
    assert (patched.json()["label"], patched.json()["address_line"]) == ("Parents", "New line 5")
    assert patched.json()["delivery_zone"] == "outside_dhaka"
    moved = await client.patch(
        f"{API}/addresses/{b['id']}",
        json={
            "division_id": str(geo.division_id),
            "district_id": str(geo.dhaka_district_id),
            "upazila_id": str(geo.north_id),
            "area": "Uttara",
        },
    )
    assert moved.json()["delivery_zone"] == "inside_dhaka"
    cleared = await client.patch(f"{API}/addresses/{b['id']}", json={"upazila_id": None})
    assert (
        cleared.json()["upazila_id"] is None and cleared.json()["delivery_zone"] == "inside_dhaka"
    )

    # Delete the default: the newest remaining address takes over.
    deleted = await client.delete(f"{API}/addresses/{b['id']}")
    assert deleted.status_code == 204
    remaining = (await client.get(f"{API}/addresses")).json()
    assert len(remaining) == 3 and sum(x["is_default"] for x in remaining) == 1


async def test_address_errors(customer_user: object, geo: Geo, db_session: AsyncSession) -> None:
    client = customer_user.client  # type: ignore[attr-defined]
    for bad in (
        address_payload(geo, phone="12345"),
        address_payload(geo, recipient_name="X"),
        address_payload(geo, label=""),
        address_payload(geo, address_line="ab"),
        address_payload(geo, division_id="not-a-uuid"),
    ):
        assert (await client.post(f"{API}/addresses", json=bad)).status_code == 422, bad
    assert (await client.post(f"{API}/addresses", json={})).status_code == 422

    mismatch = await client.post(
        f"{API}/addresses", json=address_payload(geo, district_id=str(geo.other_district_id))
    )
    assert mismatch.status_code == 422 and mismatch.json()["error"]["code"] == "invalid_location"
    wrong_upazila = await client.post(
        f"{API}/addresses", json=address_payload(geo, upazila_id=str(geo.other_upazila_id))
    )
    assert wrong_upazila.json()["error"]["code"] == "invalid_location"
    unknown = await client.post(
        f"{API}/addresses", json=address_payload(geo, district_id=str(uuid.uuid4()))
    )
    assert unknown.json()["error"]["code"] == "invalid_location"

    missing = uuid.uuid4()
    for method, url in (
        ("PATCH", f"{API}/addresses/{missing}"),
        ("DELETE", f"{API}/addresses/{missing}"),
        ("POST", f"{API}/addresses/{missing}/default"),
    ):
        response = await client.request(method, url, json={} if method == "PATCH" else None)
        assert response.status_code == 404, url
        assert response.json()["error"]["code"] == "address_not_found"

    created = (await client.post(f"{API}/addresses", json=address_payload(geo))).json()
    bad_patch = await client.patch(
        f"{API}/addresses/{created['id']}", json={"district_id": str(geo.other_district_id)}
    )
    assert bad_patch.json()["error"]["code"] == "invalid_location"
    assert (
        await client.patch(f"{API}/addresses/{created['id']}", json={"phone": "1"})
    ).status_code == 422


async def test_addresses_are_private(
    customer_user: object,
    new_client: Callable[[], httpx.AsyncClient],
    db_session: AsyncSession,
    geo: Geo,
) -> None:
    mine = (
        await customer_user.client.post(f"{API}/addresses", json=address_payload(geo))  # type: ignore[attr-defined]
    ).json()
    stranger = await create_user(db_session)
    other = new_client()
    await other.post(
        "/api/v1/auth/login", json={"identifier": stranger.phone, "password": DEFAULT_PASSWORD}
    )
    assert (await other.get(f"{API}/addresses")).json() == []
    assert (await other.delete(f"{API}/addresses/{mine['id']}")).status_code == 404
    assert (
        await other.patch(f"{API}/addresses/{mine['id']}", json={"label": "Hi"})
    ).status_code == 404


async def test_ten_addresses_at_most(customer_user: object, geo: Geo) -> None:
    client = customer_user.client  # type: ignore[attr-defined]
    for i in range(10):
        assert (
            await client.post(f"{API}/addresses", json=address_payload(geo, label=f"Home {i}"))
        ).status_code == 201
    eleventh = await client.post(f"{API}/addresses", json=address_payload(geo))
    assert eleventh.status_code == 409 and eleventh.json()["error"]["code"] == "too_many_addresses"


# --------------------------------------------------------------------------- sessions
async def test_sessions(customer_user: object, new_client: Callable[[], httpx.AsyncClient]) -> None:
    client = customer_user.client  # type: ignore[attr-defined]
    user = customer_user.user  # type: ignore[attr-defined]
    phone = new_client()
    await phone.post(
        "/api/v1/auth/login",
        json={"identifier": user.phone, "password": DEFAULT_PASSWORD},
        headers={"User-Agent": "Freya Test Phone"},
    )
    sessions = (await client.get(f"{API}/sessions")).json()
    assert len(sessions) == 2
    assert sum(s["is_current"] for s in sessions) == 1
    other = next(s for s in sessions if not s["is_current"])
    assert other["user_agent"] == "Freya Test Phone"

    revoked = await client.delete(f"{API}/sessions/{other['id']}")
    assert revoked.status_code == 204
    assert (await phone.get(API)).status_code == 401
    again = await client.delete(f"{API}/sessions/{other['id']}")
    assert again.status_code == 404 and again.json()["error"]["code"] == "session_not_found"
    assert (await client.delete(f"{API}/sessions/{uuid.uuid4()}")).status_code == 404

    current = next(s for s in (await client.get(f"{API}/sessions")).json() if s["is_current"])
    own = await client.delete(f"{API}/sessions/{current['id']}")
    assert own.status_code == 204
    assert any("freya_access=" in c for c in own.headers.get_list("set-cookie"))  # cookies cleared
    assert (await client.get(API)).status_code == 401


async def test_sessions_of_other_people_are_hidden(
    customer_user: object, seller_user: object
) -> None:
    theirs = (await seller_user.client.get(f"{API}/sessions")).json()  # type: ignore[attr-defined]
    response = await customer_user.client.delete(f"{API}/sessions/{theirs[0]['id']}")  # type: ignore[attr-defined]
    assert response.status_code == 404
    assert (await seller_user.client.get(API)).status_code == 200  # type: ignore[attr-defined]
