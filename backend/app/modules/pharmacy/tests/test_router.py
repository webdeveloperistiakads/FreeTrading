"""API tests for pharmacy.

Phase: 7
"""

import uuid
from collections.abc import Callable
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from conftest import LoggedIn
from tests.factories import create_user
from tests.factories.phase7 import picture
from tests.factories.staff import sign_in_as

V = "/api/v1"
ID = str(uuid.uuid4())
MINE = [
    ("POST", "/prescriptions/upload-url"),
    ("POST", "/prescriptions"),
    ("GET", "/prescriptions"),
    ("GET", f"/prescriptions/{ID}"),
]
STAFF = [
    ("GET", "/pharmacy/prescriptions"),
    ("GET", f"/pharmacy/prescriptions/{ID}"),
    ("POST", f"/pharmacy/prescriptions/{ID}/approve"),
    ("POST", f"/pharmacy/prescriptions/{ID}/reject"),
]


@pytest.mark.parametrize(("method", "path"), MINE + STAFF)
async def test_guests(db_client: httpx.AsyncClient, method: str, path: str) -> None:
    # the staff routes are not there at all for a stranger
    wanted = 404 if (method, path) in STAFF else 401
    assert (await db_client.request(method, V + path, json={})).status_code == wanted


async def login(
    new_client: Callable[[], httpx.AsyncClient], session: AsyncSession, role: Role
) -> httpx.AsyncClient:
    user = await create_user(session, roles=(role,))
    http = new_client()
    await sign_in_as(session, http, user)
    return http


@pytest.mark.parametrize("role", [Role.CUSTOMER, Role.SELLER_OWNER, Role.SUPPORT])
async def test_only_pharmacists_and_admins_check(
    new_client: Callable[[], httpx.AsyncClient], db_session: AsyncSession, role: Role
) -> None:
    http = await login(new_client, db_session, role)
    for method, path in STAFF:
        r = await http.request(method, V + path, json={})
        wanted = 403 if role is Role.SUPPORT else 404  # a customer login is no staff session
        assert r.status_code == wanted, f"{role} {method} {path}"


async def test_bad_input(
    customer_user: LoggedIn,
    new_client: Callable[[], httpx.AsyncClient],
    db_session: AsyncSession,
) -> None:
    http = customer_user.client
    for path, body in (
        ("/prescriptions/upload-url", {"content_type": "image/gif", "size_bytes": 5}),
        ("/prescriptions/upload-url", {"content_type": "image/png", "size_bytes": 10485761}),
        ("/prescriptions", {"file_key": "x", "patient_name": ""}),
    ):
        assert (await http.post(V + path, json=body)).status_code == 422, path
    assert (await http.get(f"{V}/prescriptions/nope")).status_code == 422
    pharmacist = await login(new_client, db_session, Role.PHARMACIST)
    base = f"{V}/pharmacy/prescriptions"
    assert (await pharmacist.get(f"{base}?status=open")).status_code == 422
    assert (await pharmacist.get(f"{base}/nope")).status_code == 422
    assert (await pharmacist.post(f"{base}/{ID}/approve", json={})).status_code == 422
    assert (await pharmacist.post(f"{base}/{ID}/reject", json={"reason": ""})).status_code == 422


async def test_upload_send_check(
    customer_user: LoggedIn,
    new_client: Callable[[], httpx.AsyncClient],
    db_session: AsyncSession,
) -> None:
    http = customer_user.client
    link = await http.post(
        f"{V}/prescriptions/upload-url",
        json={"content_type": "image/jpeg", "size_bytes": len(picture())},
    )
    assert link.status_code == 200, link.text
    from app.integrations.storage import get_storage

    await get_storage().put(link.json()["key"], picture(), "image/jpeg")
    made = await http.post(
        f"{V}/prescriptions",
        json={"file_key": link.json()["key"], "patient_name": "Rahima", "notes": "2 strips"},
    )
    assert made.status_code == 201, made.text
    pid = made.json()["id"]
    assert (await http.get(f"{V}/prescriptions")).json()["items"][0]["id"] == pid
    assert (await http.get(f"{V}/prescriptions/{pid}")).json()["file_urls"]
    pharmacist = await login(new_client, db_session, Role.PHARMACIST)
    base = f"{V}/pharmacy/prescriptions"
    assert (await pharmacist.get(base)).json()["items"][0]["id"] == pid
    assert (await pharmacist.get(f"{base}/{pid}")).json()["file_urls"]
    until = (date.today() + timedelta(days=60)).isoformat()
    approved = await pharmacist.post(f"{base}/{pid}/approve", json={"expires_on": until})
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    again = await pharmacist.post(f"{base}/{pid}/reject", json={"reason": "Changed my mind"})
    assert again.status_code == 409
    assert (await pharmacist.get(f"{base}/{ID}")).status_code == 404
    assert (await pharmacist.get(f"{base}?status=approved")).json()["items"]
