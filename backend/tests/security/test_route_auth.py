"""Every route is either on the short public list below or refuses a visitor: 401, or for the
admin's routes the 404 of any unknown address.

A new route fails this test until it has an auth dependency, or until somebody adds it to PUBLIC
on purpose.

Phase: 8
"""

import re
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import httpx
from fastapi.routing import iter_route_contexts

from app.api.deps import get_current_user, get_staff_session, get_uploader
from app.api.monitoring import monitoring_staff
from app.main import create_app
from app.modules.cart.dependencies import get_shopper
from conftest import LoggedIn

AUTH_DEPENDENCIES: tuple[Callable[..., Any], ...] = (
    get_current_user,
    get_shopper,
    get_staff_session,
    get_uploader,
    monitoring_staff,
)

V = "/api/v1"
PUBLIC = {
    # logging in
    f"POST {V}/auth/otp/request",
    f"POST {V}/auth/otp/verify",
    f"POST {V}/auth/signup",
    f"POST {V}/auth/login",
    f"POST {V}/auth/refresh",  # proves itself with the refresh cookie
    f"POST {V}/auth/logout",  # the service refuses a call with no session cookie
    f"POST {V}/auth/password/forgot",
    f"POST {V}/auth/password/reset",
    f"POST {V}/auth/google",
    f"GET {V}/auth/csrf",
    # staff sign in and invites: rate limited, answered the same for every wrong try
    f"POST {V}/staff/auth/sign-in",
    f"POST {V}/staff/auth/sign-out",
    f"GET {V}/staff/invite/check",  # proven by the invite token
    f"POST {V}/staff/invite/accept",
    f"GET {V}/staff/invite/page",  # a temporary page, development only
    # browsing
    f"GET {V}/categories",
    f"GET {V}/categories/{{slug}}",
    f"GET {V}/products",
    f"GET {V}/products/{{slug}}",
    f"GET {V}/products/{{product_id}}/related",
    f"GET {V}/products/{{product_id}}/reviews",
    f"GET {V}/products/{{product_id}}/questions",
    f"GET {V}/brands",
    f"GET {V}/search",
    f"GET {V}/search/suggest",
    f"GET {V}/sellers",
    f"GET {V}/sellers/{{slug}}",
    f"GET {V}/seller-plans",
    f"GET {V}/home",
    f"GET {V}/site-info",
    f"GET {V}/pages/{{slug:path}}",
    f"GET {V}/flash-sales/current",
    f"GET {V}/locations/divisions",
    f"GET {V}/locations/districts",
    f"GET {V}/locations/upazilas",
    f"GET {V}/locations/areas",
    # for people without an account: order number plus phone, and the contact form
    f"POST {V}/track",
    f"POST {V}/support/tickets",
    # proven by their own secret or signature, not by a login
    f"POST {V}/webhooks/pathao",
    f"POST {V}/webhooks/steadfast",
    f"POST {V}/webhooks/redx",
    # a hint only (processing asks the payment company); 404 while online payments are off
    f"POST {V}/webhooks/payments/{{method}}",
    # the pretend payment company's page: 404 unless it is switched on, never in production
    f"GET {V}/webhooks/fake-pay/{{payment_id}}",
    f"POST {V}/webhooks/fake-pay/{{payment_id}}",
    f"PUT {V}/uploads/dev-put/{{key:path}}",
    f"GET {V}/uploads/dev-get/{{key:path}}",
    f"GET {V}/uploads/dev-media/{{name}}",
    # monitoring
    "GET /health",
    "GET /health/ready",
}


def _calls(dependant: Any) -> Iterator[Callable[..., Any]]:
    for child in dependant.dependencies:
        yield child.call
        yield from _calls(child)


def routes() -> list[tuple[str, str, bool]]:
    """(method, path, has an auth dependency) for every API route of the app."""
    found = []
    for context in iter_route_contexts(create_app().routes):
        dependant = getattr(context, "dependant", None)
        if dependant is None or context.path is None:
            continue  # the OpenAPI and docs pages (development only)
        guarded = any(call in AUTH_DEPENDENCIES for call in _calls(dependant))
        for method in sorted(context.methods or ()):
            found.append((method, context.path, guarded))
    return found


ROUTES = routes()
PRIVATE = [(m, p) for m, p, _ in ROUTES if f"{m} {p}" not in PUBLIC]


def url(path: str) -> str:
    return re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)


def test_the_list_of_routes_is_complete() -> None:
    assert len(ROUTES) > 200, "routes are no longer being found: this test would check nothing"


def test_every_other_route_has_an_auth_dependency() -> None:
    open_routes = [f"{m} {p}" for m, p, guarded in ROUTES if not guarded]
    assert sorted(set(open_routes) - PUBLIC) == []


def test_the_public_list_has_no_stale_or_guarded_entries() -> None:
    known = {f"{m} {p}": guarded for m, p, guarded in ROUTES}
    assert sorted(PUBLIC - set(known)) == [], "these public entries match no route"
    assert sorted(r for r in PUBLIC if known.get(r)) == [], "these ask for a login after all"


def test_only_development_publishes_the_docs() -> None:
    from app.core.config import get_settings

    settings = get_settings()
    before = settings.ENV
    settings.ENV = "production"
    try:
        paths = {getattr(r, "path", None) for r in create_app().routes}
    finally:
        settings.ENV = before
    assert not paths & {"/docs", "/openapi.json", "/redoc"}


STAFF_AREAS = (
    f"{V}/admin/",
    f"{V}/pharmacy/",
    f"{V}/seller/",
    f"{V}/uploads/",
    "/health/deep",
    "/metrics",
)


async def wrong_answers(
    http: httpx.AsyncClient, wanted: int, paths: list[tuple[str, str]]
) -> list[str]:
    """Call each route and return those that did not answer `wanted`. One client for all of them:
    building the app anew for every route would make this take many minutes."""
    assert paths, "no routes to check"
    wrong = []
    for method, path in paths:
        r = await http.request(method, url(path))
        if r.status_code != wanted:
            wrong.append(f"{method} {path}: {r.status_code} {r.text[:200]}")
    return wrong


# behind the admin gate: a stranger is not even told they exist
HIDDEN = (f"{V}/admin/", f"{V}/pharmacy/")
STAFF_ONLY = (f"{V}/admin/", f"{V}/pharmacy/", "/health/deep", "/metrics")
MONITORING = ("/health/deep", "/metrics")


async def test_a_visitor_gets_401(db_client: httpx.AsyncClient) -> None:
    paths = [(m, p) for m, p in PRIVATE if not p.startswith(HIDDEN)]
    assert await wrong_answers(db_client, 401, paths) == []


async def test_a_visitor_finds_nothing_at_the_admin_routes(db_client: httpx.AsyncClient) -> None:
    paths = [(m, p) for m, p in PRIVATE if p.startswith(HIDDEN)]
    assert await wrong_answers(db_client, 404, paths) == []


async def test_a_customer_gets_403_in_the_seller_areas(customer_user: LoggedIn) -> None:
    paths = [
        (m, p)
        for m, p in PRIVATE
        if p.startswith(STAFF_AREAS)
        and not p.startswith(STAFF_ONLY)
        and p != f"{V}/seller/register"
    ]
    assert await wrong_answers(customer_user.client, 403, paths) == []


async def test_a_customer_login_is_nothing_to_the_staff_area(customer_user: LoggedIn) -> None:
    await nothing_for(customer_user.client)


async def test_a_shop_owner_is_no_member_of_staff(seller_user: LoggedIn) -> None:
    await nothing_for(seller_user.client)


async def nothing_for(http: httpx.AsyncClient) -> None:
    hidden = [(m, p) for m, p in PRIVATE if p.startswith(HIDDEN)]
    assert await wrong_answers(http, 404, hidden) == []
    monitoring = [(m, p) for m, p in PRIVATE if p.startswith(MONITORING)]
    assert await wrong_answers(http, 401, monitoring) == []
