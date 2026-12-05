"""API tests for support (staff endpoints: here and in test_admin_endpoints).

Phase: 7
"""

import httpx
import pytest

from conftest import LoggedIn
from tests.factories import csrf_headers

V = "/api/v1/support"
FORM = {
    "name": "Rahima Begum",
    "phone": "01712345678",
    "topic": "My order",
    "message": "My parcel has not arrived yet.",
}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/upload-url"),
        ("GET", "/tickets"),
        ("GET", "/tickets/FT-T-1001/messages"),
        ("POST", "/tickets/FT-T-1001/messages"),
    ],
)
async def test_guests(db_client: httpx.AsyncClient, method: str, path: str) -> None:
    assert (await db_client.request(method, V + path, json={})).status_code == 401


async def test_anyone_may_open_a_ticket_five_times_an_hour(
    db_client: httpx.AsyncClient,
) -> None:
    for _ in range(5):
        r = await db_client.post(f"{V}/tickets", json=FORM, headers=csrf_headers(db_client))
        assert r.status_code == 201, r.text
        assert r.json()["number"].startswith("FT-T-")
    again = await db_client.post(f"{V}/tickets", json=FORM, headers=csrf_headers(db_client))
    assert again.status_code == 429


async def test_bad_input(db_client: httpx.AsyncClient) -> None:
    for change in (
        {"name": ""},
        {"phone": "12345"},
        {"message": "short"},
        {"reply_by": "pigeon"},
        {"email": "not-an-email"},
    ):
        r = await db_client.post(
            f"{V}/tickets", json={**FORM, **change}, headers=csrf_headers(db_client)
        )
        assert r.status_code == 422, change


async def test_my_tickets(customer_user: LoggedIn) -> None:
    http = customer_user.client
    link = await http.post(f"{V}/upload-url", json={"content_type": "image/png", "size_bytes": 10})
    assert link.status_code == 200, link.text
    number = (await http.post(f"{V}/tickets", json=FORM)).json()["number"]
    assert (await http.get(f"{V}/tickets")).json()["items"][0]["number"] == number
    assert (await http.get(f"{V}/tickets/{number}/messages")).json()["messages"]
    answer = await http.post(f"{V}/tickets/{number}/messages", json={"body": "Any news?"})
    assert len(answer.json()["messages"]) == 2
    bad = await http.post(f"{V}/tickets/{number}/messages", json={"body": ""})
    assert bad.status_code == 422
    assert (await http.get(f"{V}/tickets/FT-T-1/messages")).status_code == 404
