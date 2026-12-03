"""CSRF double submit, security headers, and the shared auth dependencies."""

import httpx
import jwt
import pytest
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import OptionalUser, SellerCtx, require_role
from app.core.config import get_settings
from app.core.permissions import Role
from app.modules.users.schemas import CurrentUser
from tests.factories import create_shop_member, csrf_headers

API = "/api/v1"


async def test_security_headers_on_every_answer(client: httpx.AsyncClient) -> None:
    for path in ("/health", f"{API}/locations/divisions", f"{API}/nothing-here"):
        response = await client.get(path)
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert response.headers["content-security-policy"] == "frame-ancestors 'none'"
        assert response.headers["x-frame-options"] == "DENY"
        assert "strict-transport-security" not in response.headers  # only with Secure cookies


async def test_csrf_blocks_changes_without_the_header(customer_user: object) -> None:
    logged = customer_user.client  # type: ignore[attr-defined]
    plain = httpx.AsyncClient(transport=logged._transport, base_url="http://test")  # noqa: SLF001
    plain.cookies = logged.cookies  # same login, but no automatic X-CSRF-Token header
    try:
        missing = await plain.patch(f"{API}/me", json={"name": "Hacked Name"})
        assert missing.status_code == 403 and missing.json()["error"]["code"] == "csrf_failed"
        wrong = await plain.patch(
            f"{API}/me", json={"name": "Hacked Name"}, headers={"X-CSRF-Token": "guess"}
        )
        assert wrong.status_code == 403
        # Reading is never blocked.
        assert (await plain.get(f"{API}/me")).status_code == 200
        ok = await plain.patch(
            f"{API}/me", json={"name": "Real Name"}, headers=csrf_headers(logged)
        )
        assert ok.status_code == 200
    finally:
        await plain.aclose()


async def test_csrf_is_not_asked_of_guests(client: httpx.AsyncClient) -> None:
    """Nothing to hijack without a login cookie: the request reaches the route (and fails there)."""
    response = await client.post(f"{API}/auth/login", json={"identifier": "bad", "password": "x"})
    assert response.status_code != 403


async def test_csrf_can_be_turned_off(
    customer_user: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CSRF_ENABLED", "false")
    get_settings.cache_clear()
    try:
        logged = customer_user.client  # type: ignore[attr-defined]
        plain = httpx.AsyncClient(transport=logged._transport, base_url="http://test")  # noqa: SLF001
        plain.cookies = logged.cookies
        assert (await plain.patch(f"{API}/me", json={"name": "No Csrf"})).status_code == 200
        await plain.aclose()
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


async def test_provider_webhooks_are_not_csrf_checked(customer_user: object) -> None:
    logged = customer_user.client  # type: ignore[attr-defined]
    plain = httpx.AsyncClient(transport=logged._transport, base_url="http://test")  # noqa: SLF001
    plain.cookies = logged.cookies
    try:
        response = await plain.post(f"{API}/webhooks/anything", json={})
        assert response.status_code != 403 or response.json()["error"]["code"] != "csrf_failed"
    finally:
        await plain.aclose()


# --------------------------------------------------------------------------- dependencies
def install_probes(client: httpx.AsyncClient) -> httpx.AsyncClient:
    """Add three routes that use the shared dependencies to the app behind this client."""
    app = client.app  # type: ignore[attr-defined]

    @app.get(f"{API}/_probe/optional")
    async def optional(user: OptionalUser) -> dict[str, str | None]:
        return {"user": str(user.id) if user else None}

    @app.get(f"{API}/_probe/seller")
    async def seller(ctx: SellerCtx) -> dict[str, str]:
        return {"role": ctx.role, "shop": str(ctx.seller_id)}

    @app.get(f"{API}/_probe/shop-role")
    async def shop_role(
        user: CurrentUser = Depends(require_role(Role.SELLER_OWNER, Role.SELLER_STAFF)),  # noqa: B008
    ) -> dict[str, str]:
        return {"name": user.name}

    return client


async def test_optional_user_is_none_for_guests_and_bad_cookies(
    db_client: httpx.AsyncClient, customer_user: object
) -> None:
    probe = install_probes(db_client)
    assert (await probe.get(f"{API}/_probe/optional")).json() == {"user": None}
    probe.cookies.set("freya_access", "garbage")
    assert (await probe.get(f"{API}/_probe/optional")).json() == {"user": None}
    probe.cookies.clear()

    logged = install_probes(customer_user.client)  # type: ignore[attr-defined]
    seen = await logged.get(f"{API}/_probe/optional")
    assert seen.json() == {"user": str(customer_user.user.id)}  # type: ignore[attr-defined]


async def test_seller_member_and_role_checks(
    db_client: httpx.AsyncClient,
    customer_user: object,
    seller_user: object,
    admin_user: object,
    db_session: AsyncSession,
) -> None:
    guest = install_probes(db_client)
    customer = install_probes(customer_user.client)  # type: ignore[attr-defined]
    seller = install_probes(seller_user.client)  # type: ignore[attr-defined]
    admin = install_probes(admin_user.client)  # type: ignore[attr-defined]
    assert (await guest.get(f"{API}/_probe/seller")).status_code == 401
    assert (await customer.get(f"{API}/_probe/seller")).status_code == 403
    # the role alone is not enough: the person must belong to a shop
    assert (await seller.get(f"{API}/_probe/seller")).status_code == 403
    shop = await create_shop_member(db_session, seller_user.user.id)  # type: ignore[attr-defined]
    ok = await seller.get(f"{API}/_probe/seller")
    assert ok.status_code == 200 and ok.json() == {"role": "owner", "shop": str(shop)}
    # Any one of several roles is enough.
    assert (await seller.get(f"{API}/_probe/shop-role")).status_code == 200
    assert (await customer.get(f"{API}/_probe/shop-role")).status_code == 403
    # a staff session is no customer login
    assert (await admin.get(f"{API}/_probe/seller")).status_code == 401
    assert (await admin.get(f"{API}/_probe/shop-role")).status_code == 401


async def test_bad_cookies_give_the_right_401(
    db_client: httpx.AsyncClient, customer_user: object
) -> None:
    secret = get_settings().JWT_SECRET
    sid = "00000000-0000-0000-0000-000000000000"
    uid = str(customer_user.user.id)  # type: ignore[attr-defined]
    base = {"sub": uid, "typ": "access", "jti": "x", "sid": sid}

    def cookie(**changes: object) -> str:
        return jwt.encode({**base, "exp": 9999999999, **changes}, secret, "HS256")

    cases = {
        "garbage": ("not_logged_in", "garbage"),
        "expired": ("token_expired", cookie(exp=1)),
        "not_a_uuid": ("not_logged_in", cookie(sub="abc")),
        "no_session_claim": (
            "not_logged_in",
            jwt.encode(
                {**{k: v for k, v in base.items() if k != "sid"}, "exp": 9999999999},
                secret,
                "HS256",
            ),
        ),
        "unknown_session": ("session_expired", cookie()),
        "wrong_kind": ("not_logged_in", cookie(typ="signup")),
    }
    for name, (code, value) in cases.items():
        db_client.cookies.set("freya_access", value)
        response = await db_client.get(f"{API}/me")
        assert response.status_code == 401, name
        assert response.json()["error"]["code"] == code, name


async def test_a_blocked_user_with_a_valid_cookie_is_refused(
    customer_user: object, db_session: object
) -> None:
    customer_user.user.status = "blocked"  # type: ignore[attr-defined]
    await db_session.flush()  # type: ignore[attr-defined]
    response = await customer_user.client.get(f"{API}/me")  # type: ignore[attr-defined]
    assert response.status_code == 403 and response.json()["error"]["code"] == "account_blocked"
