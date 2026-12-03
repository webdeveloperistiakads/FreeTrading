"""Phase 7 from the outside, over HTTP: no medicine without an approved prescription.

(The return, review and contact form flows run over HTTP in those modules' router tests.)

Phase: 7
"""

from collections.abc import Callable
from datetime import date, timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.integrations.storage import get_storage
from tests.factories import DEFAULT_PASSWORD, create_user
from tests.factories.checkout import fill, idempotency
from tests.factories.phase7 import medicine, phone_of, picture
from tests.factories.seller import make_world, one
from tests.factories.staff import staff_sign_in

V = "/api/v1"


async def sign_in(new_client: Callable[[], httpx.AsyncClient], phone: str) -> httpx.AsyncClient:
    http = new_client()
    r = await http.post(f"{V}/auth/login", json={"identifier": phone, "password": DEFAULT_PASSWORD})
    assert r.status_code == 200, r.text
    return http


async def test_medicine_needs_an_approved_prescription(
    new_client: Callable[[], httpx.AsyncClient], db_session: AsyncSession
) -> None:
    pharmacist_user = await create_user(db_session, roles=(Role.PHARMACIST,))
    world = await make_world(db_session)
    item = await medicine(db_session, world.context.seller_id)
    await fill(db_session, world.buyer, (item.variant_id, 1))
    me = await sign_in(new_client, await phone_of(db_session, world.buyer.user_id))
    pharmacist = new_client()
    await staff_sign_in(db_session, pharmacist, pharmacist_user)
    ask = {"address_id": str(world.buyer.address_id)}

    quote = (await me.post(f"{V}/checkout/quote", json=ask)).json()
    assert quote["can_place"] is False
    assert [p["code"] for p in quote["problems"]] == ["needs_prescription"]
    order = {**ask, "expected_total_poisha": quote["total_poisha"]}
    refused = await me.post(f"{V}/checkout/place", json=order, headers=idempotency())
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "needs_prescription"

    link = await me.post(
        f"{V}/prescriptions/upload-url",
        json={"content_type": "image/jpeg", "size_bytes": len(picture())},
    )
    await get_storage().put(link.json()["key"], picture(), "image/jpeg")
    sent = await me.post(
        f"{V}/prescriptions", json={"file_key": link.json()["key"], "patient_name": "Rahima"}
    )
    assert sent.status_code == 201, sent.text
    waiting = (await me.post(f"{V}/checkout/quote", json=ask)).json()
    assert waiting["can_place"] is False  # waiting is not approved
    approved = await pharmacist.post(
        f"{V}/pharmacy/prescriptions/{sent.json()['id']}/approve",
        json={"expires_on": (date.today() + timedelta(days=90)).isoformat()},
    )
    assert approved.status_code == 200, approved.text

    quote = (await me.post(f"{V}/checkout/quote", json=ask)).json()
    assert quote["can_place"] is True, quote["problems"]
    placed = await me.post(f"{V}/checkout/place", json=order, headers=idempotency())
    assert placed.status_code == 201, placed.text
    linked = await one(
        db_session,
        "SELECT prescription_id FROM order_items WHERE variant_id = :v",
        v=item.variant_id,
    )
    assert str(linked) == sent.json()["id"]
