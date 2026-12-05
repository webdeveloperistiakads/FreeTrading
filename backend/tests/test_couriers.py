"""The courier integrations, against a pretend HTTP server. The real services were never called."""

import json
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest

from app.core.config import get_settings
from app.integrations.couriers import get_courier, get_webhook_reader, http, pathao, redx, steadfast
from app.integrations.couriers.base import (
    CourierError,
    Place,
    ShipmentRequest,
    local_phone,
    normalise_key,
    taka,
)
from app.integrations.couriers.fake import FakeCourier
from tests.factories.settings import GATEWAY

REQUEST = ShipmentRequest(
    reference="FT-1-A",
    recipient_name="Rafiq",
    recipient_phone="+8801712345678",
    destination=Place("Dhaka", "Uttara", "Dhaka North", "House 1"),
    cod_amount_poisha=125_050,
    weight_grams=1200,
    quantity=2,
    description="Jug x2",
    note=None,
    pickup_name="Keeper",
    pickup_phone="+8801811000000",
    pickup=Place("Dhaka", "Mirpur", None, "House 3"),
)

Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
def live(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[httpx.Request]]:
    """COURIERS_MODE=live with made-up settings; every request lands in the list."""
    s = get_settings()
    for name, value in {
        "COURIERS_MODE": "live",
        "PATHAO_BASE_URL": "https://pathao.test",
        "PATHAO_STORE_ID": "7",
        "PATHAO_CLIENT_ID": "id",
        "PATHAO_CLIENT_SECRET": "secret",
        "STEADFAST_BASE_URL": "https://steadfast.test/api/v1",
        "STEADFAST_API_KEY": "k",
        "STEADFAST_SECRET": "s",
        "REDX_BASE_URL": "https://redx.test/v1",
        "REDX_TOKEN": "t",
        "REDX_PICKUP_STORE_ID": "3",
    }.items():
        monkeypatch.setattr(s, name, value)
    monkeypatch.setattr(http, "BACKOFF_SECONDS", 0)
    pathao._token.clear()
    seen: list[httpx.Request] = []
    yield seen
    http.transport = None
    pathao._token.clear()


def serve(seen: list[httpx.Request], routes: dict[str, Any]) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        for path, answer in routes.items():
            if request.url.path.endswith(path):
                return answer(request) if callable(answer) else httpx.Response(200, json=answer)
        return httpx.Response(404, json={})

    http.transport = httpx.MockTransport(handle)


def test_helpers() -> None:
    assert normalise_key(" Order.Out_For-Delivery ") == "order_out_for_delivery"
    assert local_phone("+8801712345678") == "01712345678" and local_phone("017") == "017"
    assert taka(125_050) == 1251 and taka(125_049) == 1250


def test_fake_mode_never_gives_a_real_courier() -> None:
    for name in ("pathao", "steadfast", "redx"):
        courier = get_courier(name)
        assert isinstance(courier, FakeCourier) and courier.name == name
    with pytest.raises(CourierError):
        get_courier("dhl")


@pytest.mark.parametrize(
    ("module", "raw", "ours"),
    [
        (pathao, "order.picked", "picked"),
        (pathao, "order.in-transit", "in_transit"),
        (pathao, "order.assigned-for-delivery", "out_for_delivery"),
        (pathao, "Delivered", "delivered"),
        (pathao, "order.delivery-failed", "failed"),
        (pathao, "order.returned", "returned"),
        (pathao, "order.pickup-requested", None),
        (steadfast, "delivered", "delivered"),
        (steadfast, "partial_delivered", "delivered"),
        (steadfast, "cancelled", "failed"),
        (steadfast, "delivered_approval_pending", None),
        (redx, "delivery-in-progress", "out_for_delivery"),
        (redx, "returned", "returned"),
        (redx, "pickup-pending", None),
    ],
)
def test_status_mapping(module: Any, raw: str, ours: str | None) -> None:
    assert module.map_status(raw) == ours


def test_webhook_parsing() -> None:
    p = get_webhook_reader("pathao").parse_webhook(
        {"consignment_id": 9, "event": "order.delivered", "updated_at": "2026-11-26T10:00:00Z"}
    )
    assert p is not None and p.consignment_id == "9" and p.status == "delivered"
    assert p.occurred_at is not None
    s = get_webhook_reader("steadfast").parse_webhook(
        {"tracking_code": "T1", "status": "delivered", "updated_at": "yesterday"}
    )
    assert s is not None and s.tracking_code == "T1" and s.occurred_at is None
    r = get_webhook_reader("redx").parse_webhook({"tracking_number": "R1", "status": "returned"})
    assert r is not None and r.status == "returned"
    for name in ("pathao", "steadfast", "redx"):
        assert get_webhook_reader(name).parse_webhook({"status": "x"}) is None


async def test_pathao_token_book_track_quote(live: list[httpx.Request]) -> None:
    tokens: list[dict[str, str]] = []

    def token(request: httpx.Request) -> httpx.Response:
        tokens.append(json.loads(request.content))
        return httpx.Response(
            200, json={"access_token": f"a{len(tokens)}", "refresh_token": "r", "expires_in": 30}
        )

    serve(
        live,
        {
            "issue-token": token,
            "price-plan": {"data": {"final_price": 70}},
            "/orders": {"data": {"consignment_id": "DL1", "delivery_fee": 60}},
            "/info": {"data": {"order_status": "Delivered"}},
        },
    )
    courier = get_courier("pathao")
    booking = await courier.book(REQUEST)
    assert (booking.consignment_id, booking.delivery_charge_poisha) == ("DL1", 6000)
    sent = json.loads(live[-1].content)
    assert sent["amount_to_collect"] == 1251 and sent["recipient_phone"] == "01712345678"
    assert live[-1].headers["authorization"] == "Bearer a1"
    update = await courier.track("DL1", "DL1")
    assert update is not None and update.status == "delivered"
    assert await courier.quote(REQUEST.destination, 1000) == 7000
    # the 30 second token is refreshed with the refresh token
    assert tokens[0]["grant_type"] == "client_credentials"
    assert tokens[1]["grant_type"] == "refresh_token"
    with pytest.raises(CourierError):
        await courier.cancel("DL1", "DL1")


async def test_pathao_falls_back_to_the_credentials(live: list[httpx.Request]) -> None:
    pathao._token.update(refresh="old", expires=0)

    def token(request: httpx.Request) -> httpx.Response:
        if b"refresh_token" in request.content:
            return httpx.Response(401, json={})
        return httpx.Response(200, json={"access_token": "fresh"})

    serve(live, {"issue-token": token, "/info": {"data": {}}})
    assert await get_courier("pathao").track("1", "1") is None


async def test_pathao_without_settings_or_data(
    live: list[httpx.Request], monkeypatch: pytest.MonkeyPatch
) -> None:
    serve(live, {"issue-token": {"access_token": "a"}, "/orders": {"data": {}}, "/info": {}})
    courier = get_courier("pathao")
    with pytest.raises(CourierError):
        await courier.book(REQUEST)
    with pytest.raises(CourierError):
        await courier.track("1", "1")
    pathao._token.clear()
    monkeypatch.setattr(get_settings(), "PATHAO_CLIENT_ID", "")
    with pytest.raises(CourierError):
        await courier.track("1", "1")
    monkeypatch.setattr(get_settings(), "PATHAO_BASE_URL", "")
    with pytest.raises(CourierError):
        await courier.track("1", "1")


async def test_steadfast(live: list[httpx.Request], monkeypatch: pytest.MonkeyPatch) -> None:
    serve(
        live,
        {
            "create_order": {"consignment": {"consignment_id": 5, "tracking_code": "ST5"}},
            "status_by_trackingcode/ST5": {"delivery_status": "delivered"},
            "status_by_trackingcode/NONE": {},
        },
    )
    courier = get_courier("steadfast")
    booking = await courier.book(REQUEST)
    assert (booking.consignment_id, booking.tracking_code) == ("5", "ST5")
    assert live[-1].headers["api-key"] == "k"
    update = await courier.track("5", "ST5")
    assert update is not None and update.status == "delivered"
    assert await courier.track("5", "NONE") is None
    assert await courier.quote(REQUEST.destination, 1) == 6000
    assert await courier.label("ST5") is None
    with pytest.raises(CourierError):
        await courier.cancel("5", "ST5")
    serve(live, {"create_order": {"message": "bad phone"}})
    with pytest.raises(CourierError, match="bad phone"):
        await courier.book(REQUEST)
    monkeypatch.setattr(get_settings(), "STEADFAST_API_KEY", "")
    with pytest.raises(CourierError):
        await courier.book(REQUEST)


async def test_redx(live: list[httpx.Request], monkeypatch: pytest.MonkeyPatch) -> None:
    serve(
        live,
        {
            "areas": {"areas": [{"id": 11, "name": "Uttara"}]},
            "parcel": {"tracking_id": "RX1"},
            "parcel/info/RX1": {"parcel": {"status": "delivered"}},
            "parcel/info/NONE": {},
            "charge_calculator": {"deliveryCharge": 80},
        },
    )
    courier = get_courier("redx")
    assert (await courier.book(REQUEST)).tracking_code == "RX1"
    assert json.loads(live[-1].content)["delivery_area_id"] == 11
    update = await courier.track("RX1", "RX1")
    assert update is not None and update.status == "delivered"
    assert await courier.track("x", "NONE") is None
    assert await courier.quote(REQUEST.destination, 500) == 8000
    with pytest.raises(CourierError, match="no delivery area"):
        await courier.quote(Place("Dhaka", "Nowhere"), 1)
    with pytest.raises(CourierError):
        await courier.cancel("RX1", "RX1")
    serve(live, {"areas": {"areas": [{"id": 11, "name": "Uttara"}]}, "parcel": {}})
    with pytest.raises(CourierError):
        await courier.book(REQUEST)
    monkeypatch.setattr(get_settings(), "REDX_TOKEN", "")
    with pytest.raises(CourierError):
        await courier.book(REQUEST)


@pytest.mark.parametrize(
    ("method", "error", "tries"),
    [
        ("GET", httpx.ReadTimeout, 4),
        ("POST", httpx.ConnectError, 4),
        ("POST", httpx.ReadTimeout, 1),  # it may have arrived: never book twice
    ],
)
async def test_retries_only_what_is_safe(
    live: list[httpx.Request], method: str, error: type[httpx.TransportError], tries: int
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise error("boom", request=request)

    serve(live, {"/x": fail})
    with pytest.raises(CourierError):
        await http.request(method, "https://courier.test/x")
    assert len(live) == tries


async def test_a_retry_can_succeed_and_bad_answers_fail(live: list[httpx.Request]) -> None:
    def flaky(request: httpx.Request) -> httpx.Response:
        if len(live) == 1:
            raise httpx.ConnectError("boom", request=request)
        return httpx.Response(200, json={"ok": 1})

    serve(live, {"/x": flaky})
    assert await http.request("GET", "https://courier.test/x") == {"ok": 1}
    for answer in (
        httpx.Response(500, text="down"),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[1]),
    ):
        serve(live, {"/x": lambda _request, a=answer: a})
        with pytest.raises(CourierError):
            await http.request("GET", "https://courier.test/x")


def test_production_refuses_fake_couriers() -> None:
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(ENV="production", JWT_SECRET="x" * 40, COURIERS_MODE="fake")
    with pytest.raises(ValidationError):
        Settings(COURIERS_MODE="maybe")
    assert Settings(
        ENV="production",
        JWT_SECRET="x" * 40,
        COURIERS_MODE="live",
        COOKIE_SECURE=True,
        STORAGE_BACKEND="s3",
        STAFF_SECRET_KEY="t" * 40,
        ADMIN_GATE_KEY="g" * 40,
        **GATEWAY,
    )
