"""The generic HTTP SMS gateway, part counting and the SMS settings. A fake HTTP server answers
every call: nothing here ever reaches the internet."""

import json
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.integrations.sms import get_sms_provider
from app.integrations.sms.base import SmsError, SmsNetworkError
from app.integrations.sms.http import HttpSmsConfig, HttpSmsProvider, format_phone, succeeded
from app.integrations.sms.parts import sms_parts

PHONE = "+8801712345678"
KEY = "test-gateway-key-9f3a"
URL = "https://gateway.test/api/send"


def config(**changes: Any) -> HttpSmsConfig:
    values: dict[str, Any] = {"url": URL, "api_key": KEY, "success_match": "status=SUCCESS"}
    return HttpSmsConfig(**{**values, **changes})


class Gateway:
    """The fake HTTP server: remembers the requests and gives one fixed answer."""

    def __init__(
        self, status: int = 200, body: object = None, error: type[Exception] | None = None
    ) -> None:
        self.status = status
        self.body = {"status": "SUCCESS", "data": [{"id": 77}]} if body is None else body
        self.error = error
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.error is not None:
            raise self.error(f"failed for {request.url}")  # type: ignore[call-arg]
        if isinstance(self.body, str):
            return httpx.Response(self.status, text=self.body)
        return httpx.Response(self.status, json=self.body)

    def provider(self, **changes: Any) -> HttpSmsProvider:
        return HttpSmsProvider(config(**changes), transport=httpx.MockTransport(self))


def form(request: httpx.Request) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(request.content.decode()).items()}


async def test_post_with_the_key_in_the_body() -> None:
    gateway = Gateway()
    provider = gateway.provider(
        sender_id="FREYA",
        message_id_field="data.0.id",
        field_to="number",
        field_message="msg",
        field_sender="senderid",
        field_reference="csms_id",
        extra_fields="type=text",
    )
    assert await provider.send(PHONE, "Hello & bye", "a" * 32) == "77"
    (request,) = gateway.requests
    assert request.method == "POST" and str(request.url) == URL
    assert form(request) == {
        "api_key": KEY,
        "number": "8801712345678",
        "msg": "Hello & bye",
        "senderid": "FREYA",
        "csms_id": "a" * 20,
        "type": "text",
    }


async def test_json_body_bearer_and_basic() -> None:
    gateway = Gateway()
    await gateway.provider(auth_style="header_bearer", body_format="json").send(PHONE, "Hi")
    await gateway.provider(
        auth_style="basic",
        api_key="",
        username="user",
        password="pass-word",
        phone_format="local01",
    ).send(PHONE, "Hi")
    bearer, basic = gateway.requests
    assert bearer.headers["Authorization"] == f"Bearer {KEY}"
    assert json.loads(bearer.content) == {"to": "8801712345678", "message": "Hi"}
    assert basic.headers["Authorization"].startswith("Basic ")
    assert form(basic) == {"to": "01712345678", "message": "Hi"}


async def test_get_with_everything_in_the_address() -> None:
    gateway = Gateway(body="OK: 1101")
    provider = gateway.provider(
        method="GET",
        auth_style="query",
        success_match="OK",
        phone_format="plus880",
        url=f"{URL}?route=2",
    )
    assert await provider.send(PHONE, "Hi") is None
    query = gateway.requests[0].url.params
    assert dict(query) == {"route": "2", "api_key": KEY, "to": PHONE, "message": "Hi"}


@pytest.mark.parametrize(
    ("style", "expected"),
    [("plus880", "+8801712345678"), ("880", "8801712345678"), ("local01", "01712345678")],
)
def test_phone_formats(style: str, expected: str) -> None:
    assert format_phone(PHONE, style) == expected


def test_success_match() -> None:
    assert succeeded('{"response_code": 202}', "response_code=202")
    assert succeeded('{"a": {"ok": true}}', "a.ok=TRUE")
    assert not succeeded('{"response_code": 1007}', "response_code=202")
    assert not succeeded('{"other": 1}', "response_code=202")
    assert succeeded("SMS SUBMITTED", "SUBMITTED") and not succeeded("ERROR", "SUBMITTED")
    assert succeeded("code=202 accepted", "code=202")  # an answer that is not JSON


async def test_a_gateway_that_says_no_gives_a_safe_reason() -> None:
    echo = f"bad request key={KEY} to=8801712345678 msg=Your code is 482913 ref 99887766"
    gateway = Gateway(body=echo)
    with pytest.raises(SmsError) as caught:
        await gateway.provider().send(PHONE, "Your code is 482913")
    error = caught.value
    assert not isinstance(error, SmsNetworkError) and not error.maybe_sent
    assert error.reason.startswith("gateway answered 200: bad request")
    for private in (KEY, "1712345678", "482913", "99887766"):
        assert private not in error.reason


async def test_an_error_status_fails_even_with_the_success_text() -> None:
    with pytest.raises(SmsError, match="gateway answered 500"):
        await Gateway(status=500).provider().send(PHONE, "Hi")


@pytest.mark.parametrize("failure", [httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout])
async def test_an_unreachable_gateway_may_be_tried_again(failure: type[Exception]) -> None:
    gateway = Gateway(error=failure)
    with pytest.raises(SmsNetworkError) as caught:
        await gateway.provider(auth_style="query", method="GET").send(PHONE, "Hi")
    assert KEY not in str(caught.value) and caught.value.__suppress_context__


@pytest.mark.parametrize("failure", [httpx.ReadTimeout, httpx.ReadError, httpx.RemoteProtocolError])
async def test_no_answer_after_sending_is_never_tried_again(failure: type[Exception]) -> None:
    with pytest.raises(SmsError) as caught:
        await Gateway(error=failure).provider().send(PHONE, "Hi")
    assert caught.value.maybe_sent and not isinstance(caught.value, SmsNetworkError)


async def test_a_missing_message_id_is_not_an_error() -> None:
    assert await Gateway().provider(message_id_field="nothing.here").send(PHONE, "Hi") is None
    plain = Gateway(body="OK")
    provider = plain.provider(success_match="OK", message_id_field="id")
    assert await provider.send(PHONE, "Hi") is None


async def test_incomplete_settings_send_nothing() -> None:
    gateway = Gateway()
    with pytest.raises(SmsError, match="SUCCESS_MATCH"):
        await gateway.provider(success_match="").send(PHONE, "Hi")
    assert gateway.requests == []
    assert config(method="GET").problems() and config(url="gateway.test").problems()
    assert config(auth_style="basic").problems() and config(api_key="").problems()
    assert config(phone_format="01").problems() and not config().problems()


@pytest.mark.parametrize(
    ("text", "parts"),
    [
        ("a" * 160, 1),
        ("a" * 161, 2),
        ("a" * 306, 2),
        ("a" * 307, 3),
        ("{" * 80, 1),  # two characters each
        ("{" * 81, 2),
        ("আ" * 70, 1),
        ("আ" * 71, 2),
        ("আ" * 134, 2),
        ("আ" * 135, 3),
        ("Total ৳1,290 " + "a" * 58, 2),  # one taka sign makes the whole text Unicode
        ("😀" * 35, 1),
        ("😀" * 36, 2),
        ("", 1),
    ],
)
def test_parts(text: str, parts: int) -> None:
    assert sms_parts(text) == parts


GOOD = {
    "SMS_PROVIDER": "http",
    "SMS_HTTP_URL": URL,
    "SMS_API_KEY": KEY,
    "SMS_SUCCESS_MATCH": "status=SUCCESS",
}


def settings(**values: Any) -> Settings:
    return Settings(_env_file=None, **values)  # type: ignore[call-arg]


def test_empty_settings_mean_the_defaults() -> None:
    built = settings(**GOOD, SMS_HTTP_METHOD="", SMS_FIELD_TO="", SMS_PHONE_FORMAT="").sms_http()
    assert (built.method, built.auth_style, built.field_to, built.phone_format) == (
        "POST",
        "body",
        "to",
        "880",
    )
    assert built.timeout_seconds == 10


@pytest.mark.parametrize(
    "changes",
    [
        {"SMS_PROVIDER": "gateway_bd"},
        {"SMS_HTTP_URL": ""},
        {"SMS_SUCCESS_MATCH": ""},
        {"SMS_FALLBACK_PROVIDER": "http"},
        {"SMS_FALLBACK_PROVIDER": "http_fallback"},  # its own settings are missing
    ],
)
def test_wrong_sms_settings_stop_the_start_without_showing_the_key(
    changes: dict[str, str],
) -> None:
    with pytest.raises(ValidationError) as caught:
        settings(**{**GOOD, **changes})
    assert KEY not in str(caught.value)


def test_outside_development_https_and_no_fake_fallback() -> None:
    staging = {
        "ENV": "staging",
        "JWT_SECRET": "s" * 48,
        "STAFF_SECRET_KEY": "t" * 48,
        "ADMIN_GATE_KEY": "g" * 48,
        "COOKIE_SECURE": True,
        "DEBUG": False,
    }
    settings(**staging, **GOOD)
    with pytest.raises(ValidationError, match="https"):
        settings(**staging, **{**GOOD, "SMS_HTTP_URL": "http://gateway.test"})
    with pytest.raises(ValidationError, match="only allowed in development"):
        settings(**staging, **GOOD, SMS_FALLBACK_PROVIDER="fake")
    with pytest.raises(ValidationError, match="not allowed in production"):
        settings(**{**staging, "ENV": "production"}, COURIERS_MODE="live", STORAGE_BACKEND="s3")


def test_the_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    built = settings(
        **GOOD,
        SMS_FALLBACK_PROVIDER="http_fallback",
        SMS_FALLBACK_HTTP_URL="https://second.test/send",
        SMS_FALLBACK_API_KEY="second-key",
        SMS_FALLBACK_SUCCESS_MATCH="OK",
    )
    monkeypatch.setattr("app.integrations.sms.get_settings", lambda: built)
    first, second = get_sms_provider(), get_sms_provider("http_fallback")
    assert isinstance(first, HttpSmsProvider) and first.config.url == URL
    assert isinstance(second, HttpSmsProvider) and second.config.api_key == "second-key"
    with pytest.raises(ValueError, match="unknown"):
        get_sms_provider("pigeon")
