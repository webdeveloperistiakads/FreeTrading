"""Every /admin endpoint, found from the OpenAPI schema so that none can be forgotten.

For each one: not logged in (404, like any unknown address), a customer or seller (404), support (200 on what it may read,
403 on everything else), an admin (success, in test_every_endpoint_works_for_an_admin), and bad
input (422). Every change an admin makes leaves an audit row.

Phase: 6
"""

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.permissions import Role
from app.main import create_app
from app.modules.engagement.dependencies import build_engagement_service
from app.modules.engagement.schemas import ReviewIn
from app.modules.returns.dependencies import build_return_requests
from app.modules.returns.schemas import ReturnIn, ReturnItemIn
from app.modules.support.dependencies import build_support_service
from app.modules.support.schemas import TicketIn
from conftest import LoggedIn
from tests.factories import create_category, create_user
from tests.factories.checkout import idempotency
from tests.factories.money import delivered, parcel_id, placed, priced, verified_account
from tests.factories.payments import online_order, pay, payment_id, switch_on
from tests.factories.phase7 import received_parcel
from tests.factories.seller import make_world, one, set_shop
from tests.factories.staff import sign_in_as

A = "/api/v1/admin"
ID = str(uuid.uuid4())


def operations() -> list[tuple[str, str]]:
    """(METHOD, path template) of every admin endpoint."""
    paths = create_app().openapi()["paths"]
    return sorted(
        (method.upper(), path)
        for path, item in paths.items()
        if path.startswith(A + "/")
        for method in item
    )


# any active member of staff may ask who they are and manage their own sessions and step-up
OWN = {
    ("GET", f"{A}/sessions"),
    ("POST", f"{A}/sessions/end-all"),
    ("POST", f"{A}/sessions/{{session_id}}/end"),
    ("POST", f"{A}/step-up"),
}
ANY_STAFF = {("GET", f"{A}/me")}
# what support may read: orders (with their refunds) and users; reviews are no support screen in the
# admin design
SUPPORT_READS = {
    ("GET", f"{A}/orders"),
    ("GET", f"{A}/orders/{{number}}"),
    ("GET", f"{A}/users"),
    ("GET", f"{A}/users/{{user_id}}"),
    ("GET", f"{A}/refunds"),
    ("GET", f"{A}/refunds/{{refund_id}}"),
}
OPS = operations()
# support tickets are support's own work: it reads and changes them (every change is audited)
SUPPORT_WORKS = {(m, p) for m, p in OPS if p.startswith((f"{A}/tickets", f"{A}/ticket-staff"))}


def filled(path: str) -> str:
    return re.sub(r"\{[^}]+\}", ID, path)


def test_the_list_is_complete() -> None:
    assert len(OPS) >= 70 and SUPPORT_READS <= set(OPS)


@pytest.mark.parametrize(("method", "path"), OPS)
async def test_guests(db_client: httpx.AsyncClient, method: str, path: str) -> None:
    r = await db_client.request(method, filled(path), json={}, headers=idempotency())
    assert r.status_code == 404, f"{method} {path}: {r.status_code} {r.text}"
    assert r.json()["error"]["message"] == "Not Found"


@pytest.mark.parametrize("role", [Role.CUSTOMER, Role.SELLER_OWNER, Role.PHARMACIST])
async def test_other_people_are_refused(
    new_client: Any, db_session: AsyncSession, role: Role
) -> None:
    http = await signed_in(new_client, db_session, role)
    for method, path in OPS:
        if role is Role.PHARMACIST and (method, path) in OWN:
            continue  # their own: tests/test_staff_sign_in.py
        r = await http.request(method, filled(path), json={}, headers=idempotency())
        wanted = 200 if role is Role.PHARMACIST and (method, path) in ANY_STAFF else 403
        if role is not Role.PHARMACIST:
            wanted = 404  # a customer login is nothing to the staff area
        assert r.status_code == wanted, f"{role} {method} {path}: {r.status_code} {r.text}"


async def signed_in(new_client: Any, session: AsyncSession, role: Role) -> httpx.AsyncClient:
    user = await create_user(session, roles=(role,))
    http: httpx.AsyncClient = new_client()
    await sign_in_as(session, http, user)
    return http


async def test_support_reads_orders_users_and_refunds_and_changes_nothing(
    new_client: Any, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "RETURN_WINDOW_DAYS", 0)
    world = await make_world(db_session)
    number = await delivered(db_session, world)
    support = await signed_in(new_client, db_session, Role.SUPPORT)
    admin = await signed_in(new_client, db_session, Role.ADMIN)
    detail = (await admin.get(f"{A}/orders/{number[:-2]}")).json()
    item = detail["parcels"][0]["items"][0]
    refund = await admin.post(
        f"{A}/refunds",
        json={
            "seller_order_number": number,
            "order_item_id": item["id"],
            "qty": 1,
            "amount_poisha": 100,
            "method": "cash",
            "reason": "Scratched",
            "item_returned": True,
        },
        headers=idempotency(),
    )
    assert refund.status_code == 201, refund.text
    real = {
        "{number}": number[:-2],
        "{user_id}": detail["customer_id"],
        "{refund_id}": refund.json()["id"],
    }
    for method, path in OPS:
        url = path
        for key, value in real.items():
            url = url.replace(key, value)
        url = filled(url)
        if (method, path) in OWN:
            continue
        r = await support.request(method, url, json={}, headers=idempotency())
        if (method, path) in SUPPORT_WORKS:
            assert r.status_code not in (401, 403), f"support {method} {path}: {r.text}"
            continue
        wanted = 200 if (method, path) in SUPPORT_READS | ANY_STAFF else 403
        assert r.status_code == wanted, f"support {method} {path}: {r.status_code} {r.text}"


BAD: list[tuple[str, str, Any]] = [
    ("GET", "/sellers?status=open", None),
    ("GET", "/sellers/nope", None),
    ("POST", "/sellers/nope/approve", None),
    ("POST", f"/sellers/{ID}/reject", {}),
    ("POST", f"/sellers/{ID}/suspend", {"reason": "x"}),
    ("POST", "/sellers/nope/reactivate", None),
    ("POST", f"/sellers/{ID}/payout-accounts/nope/verify", None),
    ("PUT", f"/sellers/{ID}/commission", {"commission_bps": 20000}),
    ("GET", "/sellers/nope/balance", None),
    ("GET", f"/sellers/{ID}/ledger?type=gift", None),
    ("POST", f"/sellers/{ID}/adjustments", {"amount_poisha": 1.5, "note": "no"}),
    ("GET", "/plans/../plans?x", None),
    ("POST", "/plans", {"name": "P"}),
    ("PUT", f"/plans/{ID}", {"name": "Plan", "monthly_fee_poisha": -1, "commission_bps": 1}),
    ("DELETE", "/plans/nope", None),
    ("GET", "/payouts?status=sent", None),
    ("GET", "/payouts/nope", None),
    ("POST", "/payouts/nope/processing", None),
    ("POST", f"/payouts/{ID}/paid", {}),
    ("POST", f"/payouts/{ID}/failed", {"reason": ""}),
    ("GET", "/refunds?status=open", None),
    ("GET", "/refunds/nope", None),
    ("POST", "/refunds", {"qty": 0}),
    ("POST", f"/refunds/{ID}/process", {"reference": ""}),
    ("POST", f"/refunds/{ID}/cancel", {}),
    ("GET", "/products?status=live", None),
    ("GET", "/products/nope", None),
    ("POST", "/products/nope/approve", None),
    ("POST", f"/products/{ID}/reject", {}),
    ("POST", "/products/nope/archive", None),
    ("POST", "/categories", {"name": "A", "slug": "Bad Slug"}),
    ("PUT", f"/categories/{ID}", {}),
    ("DELETE", "/categories/nope", None),
    ("POST", "/brands", {"name": "Brand", "slug": "ok", "logo_key": "private/x"}),
    ("PUT", f"/brands/{ID}", {}),
    ("DELETE", "/brands/nope", None),
    ("POST", "/flash-sales", {"title": "Sale"}),
    ("PUT", f"/flash-sales/{ID}", {}),
    ("DELETE", "/flash-sales/nope", None),
    ("POST", "/coupons", {"code": "a b", "type": "percent", "value": 5}),
    ("PUT", f"/coupons/{ID}", {}),
    ("DELETE", "/coupons/nope", None),
    ("PUT", "/pages/terms", {"title": "T"}),
    ("POST", "/banners", {"placement": "home_hero", "title": "Hi", "link": "javascript:x"}),
    ("PUT", f"/banners/{ID}", {"placement": "side", "title": "Hi"}),
    ("DELETE", "/banners/nope", None),
    ("POST", "/home-sections", {"type": "x", "title": "Hi"}),
    ("PUT", f"/home-sections/{ID}", {}),
    ("DELETE", "/home-sections/nope", None),
    ("GET", "/users?role=owner", None),
    ("GET", "/users/nope", None),
    ("POST", "/users/nope/block", None),
    ("POST", "/users/nope/unblock", None),
    ("POST", "/users/nope/reset-sessions", None),
    ("PUT", f"/users/{ID}/roles", {"roles": ["seller_owner"]}),
    ("GET", "/orders?limit=0", None),
    ("POST", "/orders/FT-1/cancel", {"reason": ""}),
    ("POST", "/seller-orders/FT-1-A/status", {"status": "confirmed"}),
    ("GET", "/audit-logs?actor=nope", None),
    ("GET", "/reports/summary?from=yesterday", None),
    ("GET", "/reports/orders.csv?to=never", None),
    ("GET", "/reports/ledger.csv?from=1", None),
    ("GET", "/returns?status=open", None),
    ("POST", "/returns/FT-R-000001/reject", {}),
    ("GET", "/reviews?hidden=maybe", None),
    ("POST", "/reviews/nope/hide", {"reason": "Rude"}),
    ("POST", f"/reviews/{ID}/hide", {}),
    ("POST", "/reviews/nope/show", None),
    ("GET", "/tickets?status=new", None),
    ("POST", "/tickets/FT-T-1001/reply", {"body": ""}),
    ("POST", "/tickets/FT-T-1001/assign", {}),
    ("POST", "/tickets/FT-T-1001/status", {"status": "done"}),
]


async def test_bad_input(admin_user: LoggedIn) -> None:
    for method, path, body in BAD:
        if path.endswith("?x"):
            continue
        r = await admin_user.client.request(method, A + path, json=body, headers=idempotency())
        assert r.status_code == 422, f"{method} {path}: {r.status_code} {r.text}"
    # the two writes that create money insist on an Idempotency-Key
    for path in ("/refunds", f"/sellers/{ID}/adjustments"):
        r = await admin_user.client.post(A + path, json={"amount_poisha": 5, "note": "abc"})
        assert r.status_code == 422, path


class Walk:
    """Calls admin endpoints, remembers which were reached, and checks the audit log."""

    def __init__(self, http: httpx.AsyncClient, session: AsyncSession) -> None:
        self.http = http
        self.session = session
        self.reached: set[tuple[str, str]] = set()
        self.patterns = [
            (m, p, re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", p) + "$")) for m, p in OPS
        ]
        # page names may contain a slash
        self.patterns += [
            (m, p, re.compile("^" + p.replace("{slug}", ".+") + "$"))
            for m, p in OPS
            if "{slug}" in p
        ]

    async def audit_rows(self) -> int:
        return int(await one(self.session, "SELECT count(*) FROM audit_logs"))

    async def __call__(
        self, method: str, path: str, body: Any = None, *, audited: bool | None = None
    ) -> Any:
        url = A + path
        plain = url.split("?")[0]
        exact = [(m, p) for m, p, _ in self.patterns if m == method and p == plain]
        matched = exact or [(m, p) for m, p, rx in self.patterns if m == method and rx.match(plain)]
        assert matched, f"no such endpoint: {method} {path}"
        self.reached.add(matched[0])
        before = await self.audit_rows()
        r = await self.http.request(method, url, json=body, headers=idempotency())
        assert r.status_code in (200, 201, 204), f"{method} {path}: {r.status_code} {r.text}"
        if audited is None:
            audited = method != "GET"
        added = await self.audit_rows() - before
        assert (added >= 1) == audited, f"{method} {path}: {added} audit rows"
        if r.status_code == 204:
            return None
        return r.json() if "json" in r.headers["content-type"] else r.text


@pytest.mark.usefixtures("plans_on")
async def test_every_endpoint_works_for_an_admin(
    admin_user: LoggedIn, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.content.dependencies import get_content_service
    from app.modules.content.repository import ContentRepository

    monkeypatch.setattr(get_settings(), "RETURN_WINDOW_DAYS", 0)
    call = Walk(admin_user.client, db_session)
    world = await make_world(db_session)
    await priced(db_session, world, 100_000)
    seller = str(world.context.seller_id)
    account = await verified_account(db_session, world)
    await ContentRepository(db_session).upsert_page("seller/login", "Login", {"meta": {}})
    assert get_content_service

    await call("GET", "/ping", audited=False)
    assert (await call("GET", "/me", audited=False))["owner"]
    await call("GET", "/sms-messages?status=failed", audited=False)
    await call("GET", "/sms-messages/summary", audited=False)
    # shops
    await set_shop(db_session, world.context.seller_id, status="in_review")
    assert (await call("GET", "/sellers?status=in_review&q=kettle"))["items"]
    await call("GET", f"/sellers/{seller}")
    await call("POST", f"/sellers/{seller}/reject", {"reason": "Blurry photo"})
    await set_shop(db_session, world.context.seller_id, status="in_review")
    approved = await call("POST", f"/sellers/{seller}/approve")
    assert approved["status"] == "active"
    await call("POST", f"/sellers/{seller}/suspend", {"reason": "Complaints"})
    await call("POST", f"/sellers/{seller}/reactivate")
    await call("POST", f"/sellers/{seller}/payout-accounts/{account}/verify")
    own = await call("PUT", f"/sellers/{seller}/commission", {"commission_bps": 1000})
    assert own["effective_commission_bps"] == 1000
    # plans
    plan = {"name": "Growth", "monthly_fee_poisha": 119_900, "commission_bps": 500}
    made = await call("POST", "/plans", plan)
    await call("PUT", f"/plans/{made['id']}", {**plan, "sort_order": 2})
    await call("GET", "/plans")
    await call("DELETE", f"/plans/{made['id']}")
    # orders and money
    first = await placed(db_session, world)
    number = first[:-2]
    move = f"/seller-orders/{first}/status"
    for status in ("confirmed", "packed", "handed_to_courier", "out_for_delivery", "delivered"):
        await call("POST", move, {"status": status, "note": "Checked by phone"})
    from app.modules.ledger.dependencies import build_ledger_service

    await build_ledger_service(db_session).record_delivery(await parcel_id(db_session, first))
    second = await placed(db_session, world)
    await call("POST", f"/orders/{second[:-2]}/cancel", {"reason": "Customer asked"})
    assert (await call("GET", f"/orders?q={number}"))["items"][0]["number"] == number
    detail = await call("GET", f"/orders/{number}")
    await call("GET", f"/sellers/{seller}/balance")
    await call("GET", f"/sellers/{seller}/ledger")
    await call("POST", f"/sellers/{seller}/adjustments", {"amount_poisha": 100, "note": "Rounding"})
    run = await call("POST", "/payouts/run")
    assert run["created"] == 1 and run["total_poisha"] == 90_100
    payout = run["payout_ids"][0]
    assert (await call("GET", "/payouts?status=pending"))["items"]
    await call("GET", f"/payouts/{payout}")
    await call("POST", f"/payouts/{payout}/processing")
    await call("POST", f"/payouts/{payout}/failed", {"reason": "Number closed"})
    again = (await call("POST", "/payouts/run"))["payout_ids"][0]
    await call("POST", f"/payouts/{again}/paid", {"reference": "BKASH-TX1"})
    # refunds
    body = {
        "seller_order_number": first,
        "order_item_id": detail["parcels"][0]["items"][0]["id"],
        "qty": 1,
        "amount_poisha": 40_000,
        "method": "bkash",
        "reason": "Came back damaged",
        "item_returned": True,
    }
    refund = await call("POST", "/refunds", body)
    await call("POST", f"/refunds/{refund['id']}/cancel", {"reason": "Wrong amount"})
    refund = await call("POST", "/refunds", {**body, "amount_poisha": 100_000})
    await call("POST", f"/refunds/{refund['id']}/process", {"reference": "BKASH-R1"})
    await call("GET", "/refunds?status=processed")
    await call("GET", f"/refunds/{refund['id']}")
    balance = await call("GET", f"/sellers/{seller}/balance")
    assert balance["total_poisha"] == -90_000  # the commission came back with the refund
    # catalog
    product = str(world.mine.product_id)
    await call("POST", f"/products/{product}/archive")
    from app.modules.catalog.dependencies import build_catalog_service

    catalog = build_catalog_service(db_session)
    await catalog.set_status(world.mine.product_id, "draft")
    await catalog.set_status(world.mine.product_id, "pending_review")
    queue = await call("GET", "/products")
    assert [p["id"] for p in queue["items"]] == [product]
    await call("GET", f"/products/{product}")
    await call("POST", f"/products/{product}/reject", {"reason": "Wrong category"})
    await catalog.set_status(world.mine.product_id, "pending_review")
    await call("POST", f"/products/{product}/approve")
    category = {"name": "Garden", "slug": "garden", "icon_key": "plant", "sort_order": 3}
    garden = await call("POST", "/categories", category)
    await call("PUT", f"/categories/{garden['id']}", {**category, "name": "Garden things"})
    await call("GET", "/categories")
    await call("DELETE", f"/categories/{garden['id']}")
    brand = await call("POST", "/brands", {"name": "Acme", "slug": "acme"})
    await call("PUT", f"/brands/{brand['id']}", {"name": "Acme BD", "slug": "acme"})
    await call("GET", "/brands")
    await call("DELETE", f"/brands/{brand['id']}")
    # marketing
    now = datetime.now(UTC)
    sale = {
        "title": "Evening sale",
        "starts_at": now.isoformat(),
        "ends_at": (now + timedelta(hours=4)).isoformat(),
        "items": [
            {"variant_id": str(world.mine.variant_id), "sale_price_poisha": 90, "stock_limit": 5}
        ],
    }
    flash = await call("POST", "/flash-sales", sale)
    await call("PUT", f"/flash-sales/{flash['id']}", {**sale, "title": "Night sale"})
    await call("GET", "/flash-sales")
    await call("DELETE", f"/flash-sales/{flash['id']}")
    coupon = {"code": "eid10", "type": "percent", "value": 10}
    voucher = await call("POST", "/coupons", coupon)
    await call("PUT", f"/coupons/{voucher['id']}", {**coupon, "value": 15})
    await call("GET", "/coupons")
    await call("DELETE", f"/coupons/{voucher['id']}")
    banner = {"placement": "home_hero", "title": "Eid offers", "link": "/flash-sale"}
    added = await call("POST", "/banners", banner)
    await call("PUT", f"/banners/{added['id']}", {**banner, "sort_order": 1})
    await call("GET", "/banners")
    await call("DELETE", f"/banners/{added['id']}")
    section = {"type": "new_arrivals", "title": "New in"}
    part = await call("POST", "/home-sections", section)
    await call("PUT", f"/home-sections/{part['id']}", {**section, "limit": 6})
    await call("GET", "/home-sections")
    await call("DELETE", f"/home-sections/{part['id']}")
    await call("GET", "/pages")
    await call("GET", "/pages/seller/login")
    await call("PUT", "/pages/seller/login", {"title": "Sign in", "body": {"meta": {"a": 1}}})
    # people
    person = await create_user(db_session, name="Karim Uddin")
    found = await call("GET", "/users?q=Karim")
    assert found["items"][0]["id"] == str(person.id)
    await call("GET", f"/users/{person.id}")
    await call("POST", f"/users/{person.id}/block")
    await call("POST", f"/users/{person.id}/unblock")
    await call("POST", f"/users/{person.id}/reset-sessions")
    await call("PUT", f"/users/{person.id}/roles", {"roles": ["customer", "support"]})
    await create_category(db_session, "unused-extra")
    # returns: the shop did not answer in 48 hours, so an admin decides
    monkeypatch.setattr(get_settings(), "RETURN_WINDOW_DAYS", 7)
    codes = []
    for _ in range(2):
        parcel, item = await received_parcel(db_session, world)
        asked = await build_return_requests(db_session).create(
            world.buyer.user_id,
            ReturnIn(
                seller_order_number=parcel,
                items=[ReturnItemIn(order_item_id=item, qty=1)],
                reason="changed_mind",
            ),
            uuid.uuid4().hex,
        )
        codes.append(asked.number)
    await db_session.execute(
        text("UPDATE return_requests SET created_at = created_at - interval '49 hours'")
    )
    db_session.expire_all()
    assert len((await call("GET", "/returns?overdue=true"))["items"]) == 2
    await call("GET", f"/returns/{codes[0]}")
    await call("POST", f"/returns/{codes[0]}/approve")
    await call("POST", f"/returns/{codes[0]}/received")
    await call("POST", f"/returns/{codes[1]}/reject", {"reason": "Used"})
    # reviews
    review = await build_engagement_service(db_session).add_review(
        world.buyer.user_id, world.mine.product_id, ReviewIn(rating=1, body="Rude words")
    )
    assert (await call("GET", "/reviews"))["items"]
    await call("POST", f"/reviews/{review.id}/hide", {"reason": "Abusive"})
    await call("POST", f"/reviews/{review.id}/show")
    # support tickets
    ticket = await build_support_service(db_session).open_ticket(
        None,
        TicketIn(
            name="Rahima",
            phone="01712345678",
            topic="Order",
            message="Where is my parcel please?",
        ),
    )
    base = f"/tickets/{ticket.number}"
    assert (await call("GET", "/tickets?status=open"))["items"]
    people = await call("GET", "/ticket-staff")
    await call("GET", base)
    await call("POST", f"{base}/assign", {"assignee_id": people[0]["id"]})
    await call("POST", f"{base}/reply", {"body": "It is on the way."})
    await call("POST", f"{base}/status", {"status": "resolved"})
    # online payments: two wrong amounts make two problems
    switch_on(monkeypatch)
    for _ in range(2):
        bought = await online_order(db_session, world.buyer)
        assert await pay(db_session, payment_id(bought), amount=100) == "review"
    assert len((await call("GET", "/payments"))["items"]) >= 2
    problems = (await call("GET", "/payment-problems?status=open"))["items"]
    assert (await call("POST", "/payments/reconcile"))["checked"] == 2
    await call("POST", f"/payment-problems/{problems[0]['id']}/refund")
    await call("POST", f"/payment-problems/{problems[1]['id']}/reviewed", {"note": "Looked"})
    # reading
    assert (await call("GET", "/audit?limit=5", audited=False))["items"]
    assert "time,who" in await call("GET", "/audit/export.csv", audited=True)
    logs = await call("GET", "/audit-logs?limit=100")
    assert all(row["actor_user_id"] or row["actor_role"] for row in logs["items"])
    report = await call("GET", "/reports/summary")
    # two orders from before and two with returns; only the kept parcel still earns commission
    assert report["orders"] == 4 and report["commission_poisha"] == 10_000
    assert "order,placed_at" in await call("GET", "/reports/orders.csv")
    assert "created_at,shop" in await call("GET", "/reports/ledger.csv")

    # the team, sessions and step-up are walked in tests/test_staff_team.py, Access and security
    # in tests/test_admin_access.py
    elsewhere = (f"{A}/team", f"{A}/settings", f"{A}/access")
    team = {(m, p) for m, p in OPS if p.startswith(elsewhere)} | OWN
    missing = set(OPS) - call.reached - team
    assert not missing, f"not exercised: {sorted(missing)}"
