"""The payment adapters against a pretend server. Nothing here touches bKash or Nagad.

Phase: 10
"""

import base64
import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.integrations.payments import (
    available_methods,
    configured_methods,
    get_payment_provider,
)
from app.integrations.payments.base import (
    PaymentError,
    PaymentOrder,
    poisha_from_text,
    taka_text,
)
from app.integrations.payments.bkash import BkashProvider
from app.integrations.payments.fake import FakePaymentProvider
from app.integrations.payments.nagad import NagadProvider
from tests.factories.settings import GATEWAY

ORDER = PaymentOrder("FT-261129-0001", "abcdef0123456789", "+8801712345678")


@pytest.mark.parametrize(
    ("poisha", "words"), [(0, "0.00"), (5, "0.05"), (125_000, "1250.00"), (12_345, "123.45")]
)
def test_money_as_text(poisha: int, words: str) -> None:
    assert taka_text(poisha) == words and poisha_from_text(words) == poisha


@pytest.mark.parametrize(
    ("text", "poisha"),
    [
        ("12", 1200),
        ("12.5", 1250),
        (" 7.05 ", 705),
        (3, 300),
        ("", None),
        ("-1", None),
        ("1.234", None),
        ("1,000", None),
        ("abc", None),
        (None, None),
        ("1.", None),
    ],
)
def test_reading_money(text: object, poisha: int | None) -> None:
    assert poisha_from_text(text) == poisha


# --------------------------------------------------------------------------- bKash
class Bkash:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any], dict[str, str]]] = []
        self.status: dict[str, Any] = {
            "transactionStatus": "Completed",
            "amount": "1250.00",
            "trxID": "BK123",
        }
        self.answers: dict[str, dict[str, Any]] = {
            "/token/grant": {"id_token": "token-1"},
            "/create": {"statusCode": "0000", "paymentID": "P1", "bkashURL": "https://pay/P1"},
            "/execute": {"statusCode": "0000"},
            "/payment/refund": {"refundTrxID": "RF9"},
        }

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/v1/tokenized/checkout")
        self.calls.append((path, json.loads(request.content), dict(request.headers)))
        if path == "/payment/status":
            if self.status.get("after_execute") and any(c[0] == "/execute" for c in self.calls):
                return httpx.Response(200, json=self.status["after_execute"])
            return httpx.Response(200, json=self.status)
        return httpx.Response(200, json=self.answers[path])


@pytest.fixture
def bkash(monkeypatch: pytest.MonkeyPatch) -> tuple[Bkash, BkashProvider]:
    for name, value in {
        "BKASH_BASE_URL": "https://bkash.test/v1/",
        "BKASH_USERNAME": "user",
        "BKASH_PASSWORD": "pass",
        "BKASH_APP_KEY": "key",
        "BKASH_APP_SECRET": "secret",
    }.items():
        monkeypatch.setattr(get_settings(), name, value)
    server = Bkash()
    return server, BkashProvider(httpx.MockTransport(server.handle))


async def test_bkash_create_verify_refund(bkash: tuple[Bkash, BkashProvider]) -> None:
    server, provider = bkash
    made = await provider.create_payment(ORDER, 125_000, "https://shop.test/back")
    assert (made.redirect_url, made.provider_payment_id) == ("https://pay/P1", "P1")
    (_, grant, grant_headers), (_, create, create_headers) = server.calls
    assert grant == {"app_key": "key", "app_secret": "secret"}
    assert grant_headers["username"] == "user" and grant_headers["password"] == "pass"
    assert create["amount"] == "1250.00" and create["currency"] == "BDT"
    assert create["callbackURL"] == "https://shop.test/back"
    assert create["merchantInvoiceNumber"] == ORDER.reference
    assert create_headers["authorization"] == "token-1" and create_headers["x-app-key"] == "key"
    status = await provider.verify("P1")
    assert (status.state, status.amount_poisha, status.reference) == ("paid", 125_000, "BK123")
    assert (await provider.refund("P1", 5000, reference="refund1")).reference == "RF9"
    assert server.calls[-1][1]["amount"] == "50.00" and server.calls[-1][1]["trxID"] == "BK123"
    assert [c[0] for c in server.calls].count("/token/grant") == 1


async def test_bkash_executes_a_confirmed_payment(bkash: tuple[Bkash, BkashProvider]) -> None:
    server, provider = bkash
    server.status = {
        "transactionStatus": "Initiated",
        "userVerificationStatus": "Complete",
        "after_execute": {"transactionStatus": "Completed", "amount": "10", "trxID": "T"},
    }
    status = await provider.verify("P1")
    assert (status.state, status.amount_poisha) == ("paid", 1000)
    assert "/execute" in [c[0] for c in server.calls]


@pytest.mark.parametrize(
    ("word", "state"),
    [("Initiated", "pending"), ("Cancelled", "cancelled"), ("Declined", "failed")],
)
async def test_bkash_states(bkash: tuple[Bkash, BkashProvider], word: str, state: str) -> None:
    server, provider = bkash
    server.status = {"transactionStatus": word}
    assert (await provider.verify("P1")).state == state


async def test_bkash_refusals(bkash: tuple[Bkash, BkashProvider]) -> None:
    server, provider = bkash
    server.status = {"statusCode": "2062"}
    with pytest.raises(PaymentError):
        await provider.verify("P1")
    with pytest.raises(PaymentError):
        await provider.refund("P1", 1)
    server.status = {"transactionStatus": "Completed", "trxID": "T"}
    server.answers["/payment/refund"] = {"statusCode": "2071"}
    with pytest.raises(PaymentError):
        await provider.refund("P1", 1)
    server.answers["/create"] = {"statusCode": "2001"}
    with pytest.raises(PaymentError):
        await provider.create_payment(ORDER, 100, "https://x")
    server.answers["/token/grant"] = {}
    with pytest.raises(PaymentError):
        await BkashProvider(httpx.MockTransport(server.handle)).verify("P1")


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(500, json={"secret": "do-not-show"}),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[1]),
    ],
)
async def test_a_bad_answer_is_an_error_without_its_content(
    bkash: tuple[Bkash, BkashProvider], reply: httpx.Response
) -> None:
    provider = BkashProvider(httpx.MockTransport(lambda request: reply))
    with pytest.raises(PaymentError) as error:
        await provider.verify("P1")
    assert "do-not-show" not in str(error.value) and "secret" not in str(error.value)


async def test_no_connection(bkash: tuple[Bkash, BkashProvider]) -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no")

    with pytest.raises(PaymentError, match="could not be reached"):
        await BkashProvider(httpx.MockTransport(down)).verify("P1")


@pytest.mark.parametrize(
    ("query", "body", "found"),
    [
        ({"paymentID": "A1"}, b"", "A1"),
        ({}, b'{"paymentID": "B2"}', "B2"),
        ({}, b"[1]", None),
        ({}, b"\xff", None),
        ({"paymentID": "x" * 129}, b"", None),
    ],
)
def test_callbacks_only_give_an_id(query: dict[str, str], body: bytes, found: str | None) -> None:
    for provider in (BkashProvider(), FakePaymentProvider()):
        if provider.name == "fake" and (found is None or body == b""):
            continue
        callback = provider.parse_callback({}, query, body)
        assert (callback.provider_payment_id if callback else None) == found
    nagad = NagadProvider().parse_callback({}, {"payment_ref_id": "N1"}, b"")
    assert nagad is not None and nagad.provider_payment_id == "N1"
    assert NagadProvider().parse_callback({}, {}, b"") is None
    assert FakePaymentProvider().parse_callback({}, {}, b"not json") is None


# --------------------------------------------------------------------------- Nagad
def _key() -> tuple[rsa.RSAPrivateKey, str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = base64.b64encode(
        key.private_bytes(
            serialization.Encoding.DER,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    ).decode()
    public = base64.b64encode(
        key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    ).decode()
    return key, private, public


class Nagad:
    """Holds Nagad's private key and our public key, made fresh for the test."""

    def __init__(self, own: rsa.RSAPrivateKey, ours: rsa.RSAPublicKey) -> None:
        self.own, self.ours = own, ours
        self.seen: list[tuple[str, dict[str, Any]]] = []
        self.verify: dict[str, Any] = {
            "status": "Success",
            "amount": "1250.00",
            "issuerPaymentRefNo": "NG77",
        }
        self.complete: dict[str, Any] = {"status": "Success", "callBackUrl": "https://pay/N"}
        self.first: dict[str, Any] = {"paymentReferenceId": "REF1", "challenge": "c2"}
        self.refunded: dict[str, Any] = {"status": "Success", "cancelIssuerRefNo": "NR1"}

    def opened(self, body: dict[str, Any]) -> dict[str, Any]:
        plain = self.own.decrypt(base64.b64decode(body["sensitiveData"]), padding.PKCS1v15())
        self.ours.verify(
            base64.b64decode(body["signature"]), plain, padding.PKCS1v15(), hashes.SHA256()
        )
        result: dict[str, Any] = json.loads(plain)
        return result

    def sealed(self, data: dict[str, Any]) -> dict[str, str]:
        plain = json.dumps(data).encode()
        return {
            "sensitiveData": base64.b64encode(
                self.ours.encrypt(plain, padding.PKCS1v15())
            ).decode(),
            "signature": base64.b64encode(
                self.own.sign(plain, padding.PKCS1v15(), hashes.SHA256())
            ).decode(),
        }

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "/verify/payment/" in path:
            return httpx.Response(200, json=self.verify)
        body = json.loads(request.content)
        self.seen.append((path, self.opened(body)))
        if "/initialize/" in path:
            return httpx.Response(200, json=self.sealed(self.first))
        if "/complete/" in path:
            return httpx.Response(200, json=self.complete)
        return httpx.Response(200, json=self.refunded)


@pytest.fixture
def nagad(monkeypatch: pytest.MonkeyPatch) -> tuple[Nagad, NagadProvider]:
    theirs, _, their_public = _key()
    ours, our_private, _ = _key()
    for name, value in {
        "NAGAD_BASE_URL": "https://nagad.test/api/dfs",
        "NAGAD_MERCHANT_ID": "683002007104225",
        "NAGAD_MERCHANT_PRIVATE_KEY": our_private,
        "NAGAD_PG_PUBLIC_KEY": their_public,
    }.items():
        monkeypatch.setattr(get_settings(), name, value)
    server = Nagad(theirs, ours.public_key())
    return server, NagadProvider(httpx.MockTransport(server.handle))


async def test_nagad_create_verify_refund(nagad: tuple[Nagad, NagadProvider]) -> None:
    server, provider = nagad
    made = await provider.create_payment(ORDER, 125_000, "https://shop.test/back")
    assert (made.redirect_url, made.provider_payment_id) == ("https://pay/N", "REF1")
    (first_path, first), (_, second) = server.seen
    order_id = first_path.rsplit("/", 1)[1]
    assert order_id.isalnum() and len(order_id) <= 20 and order_id == first["orderId"]
    assert second["amount"] == "1250.00" and second["challenge"] == "c2"
    assert second["currencyCode"] == "050"
    status = await provider.verify("REF1")
    assert (status.state, status.amount_poisha, status.reference) == ("paid", 125_000, "NG77")
    assert (await provider.refund("REF1", 100, reference="refund-abc")).reference == "NR1"
    assert server.seen[-1][1]["cancelAmount"] == "1.00"
    assert server.seen[-1][1]["originalAmount"] == "1250.00"


@pytest.mark.parametrize(
    ("word", "state"), [("Initiated", "pending"), ("Aborted", "cancelled"), ("Failed", "failed")]
)
async def test_nagad_states(nagad: tuple[Nagad, NagadProvider], word: str, state: str) -> None:
    server, provider = nagad
    server.verify = {"status": word}
    assert (await provider.verify("REF1")).state == state


async def test_nagad_refusals(
    nagad: tuple[Nagad, NagadProvider], monkeypatch: pytest.MonkeyPatch
) -> None:
    server, provider = nagad
    server.verify = {"status": "Whatever"}
    with pytest.raises(PaymentError):
        await provider.verify("REF1")
    with pytest.raises(PaymentError):
        await provider.refund("REF1", 1)
    server.verify = {"status": "Success", "amount": "5"}
    server.refunded = {"status": "Failed"}
    with pytest.raises(PaymentError):
        await provider.refund("REF1", 1)
    server.complete = {"status": "Failed"}
    with pytest.raises(PaymentError):
        await provider.create_payment(ORDER, 100, "https://x")
    server.first = {}
    with pytest.raises(PaymentError):
        await provider.create_payment(ORDER, 100, "https://x")
    unsigned = httpx.MockTransport(lambda r: httpx.Response(200, json={"sensitiveData": "AA=="}))
    with pytest.raises(PaymentError, match="could not be checked"):
        await NagadProvider(unsigned).create_payment(ORDER, 100, "https://x")
    monkeypatch.setattr(get_settings(), "NAGAD_PG_PUBLIC_KEY", "bm90IGEga2V5")
    with pytest.raises(PaymentError, match="NAGAD_PG_PUBLIC_KEY"):
        await provider.create_payment(ORDER, 100, "https://x")
    monkeypatch.setattr(get_settings(), "NAGAD_PG_PUBLIC_KEY", _key()[2])
    monkeypatch.setattr(get_settings(), "NAGAD_MERCHANT_PRIVATE_KEY", "bm90IGEga2V5")
    with pytest.raises(PaymentError, match="NAGAD_MERCHANT_PRIVATE_KEY"):
        await provider.create_payment(ORDER, 100, "https://x")


# --------------------------------------------------------------------------- fake and factory
async def test_the_fake_company() -> None:
    fake = FakePaymentProvider()
    made = await fake.create_payment(ORDER, 1000, "https://x")
    pid = made.provider_payment_id
    assert (await fake.verify(pid)).state == "pending"
    with pytest.raises(PaymentError):
        await fake.refund(pid, 1)
    await fake.decide(pid, "paid")
    await fake.decide(pid, "failed")  # a paid payment stays paid
    assert (await fake.verify(pid)).state == "paid"
    first = await fake.refund(pid, 400, reference="a")
    assert await fake.refund(pid, 400, reference="a") == first  # the same refund once
    await fake.refund(pid, 600)
    with pytest.raises(PaymentError):
        await fake.refund(pid, 1)
    assert (await fake.verify(pid)).refunded_poisha == 1000
    listed = await fake.list_payments(datetime(2000, 1, 1, tzinfo=UTC))
    assert listed is not None and [r.provider_payment_id for r in listed] == [pid]
    assert await fake.list_payments(datetime(2999, 1, 1, tzinfo=UTC)) == []
    with pytest.raises(PaymentError):
        await fake.verify("nothing")
    assert await fake.decide("nothing", "paid") is None
    assert await BkashProvider().list_payments(datetime.now(UTC)) is None


def test_the_switch_and_the_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    assert available_methods() == []  # off by default
    assert configured_methods() == ["bkash", "nagad"]
    monkeypatch.setattr(get_settings(), "ONLINE_PAYMENTS_ENABLED", True)
    assert available_methods() == ["bkash", "nagad"]
    assert isinstance(get_payment_provider("nagad"), FakePaymentProvider)
    monkeypatch.setattr(get_settings(), "PAYMENT_PROVIDER", "live")
    assert available_methods() == []
    assert isinstance(get_payment_provider("bkash"), BkashProvider)
    assert isinstance(get_payment_provider("nagad"), NagadProvider)
    with pytest.raises(PaymentError):
        get_payment_provider("cod")


LIVE = {
    "BKASH_BASE_URL": "https://bkash.test",
    "BKASH_USERNAME": "u",
    "BKASH_PASSWORD": "p",
    "BKASH_APP_KEY": "k",
    "BKASH_APP_SECRET": "s",
}


def _server(env: str, **values: Any) -> Settings:
    return Settings(
        _env_file=None,
        ENV=env,
        JWT_SECRET="x" * 48,
        COOKIE_SECURE=True,
        COURIERS_MODE="live",
        STORAGE_BACKEND="s3",
        STAFF_SECRET_KEY="t" * 48,
        ADMIN_GATE_KEY="g" * 48,
        **GATEWAY,
        **values,
    )


def test_settings_that_are_refused() -> None:
    assert not _server("production").ONLINE_PAYMENTS_ENABLED
    _server("production", PAYMENT_PROVIDER="fake")  # allowed while switched off
    _server("staging", ONLINE_PAYMENTS_ENABLED=True, PAYMENT_PROVIDER="fake")
    _server("production", ONLINE_PAYMENTS_ENABLED=True, PAYMENT_PROVIDER="live", **LIVE)
    for values, words in (
        ({"PAYMENT_PROVIDER": "other"}, "fake or live"),
        ({"ONLINE_PAYMENTS_ENABLED": True, "PAYMENT_PROVIDER": "fake"}, "not allowed in prod"),
        ({"ONLINE_PAYMENTS_ENABLED": True, "PAYMENT_PROVIDER": "live"}, "BKASH_"),
        (
            {
                "ONLINE_PAYMENTS_ENABLED": True,
                "PAYMENT_PROVIDER": "live",
                **LIVE,
                "BKASH_BASE_URL": "http://bkash.test",
            },
            "https",
        ),
    ):
        with pytest.raises(ValidationError, match=words):
            _server("production", **values)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, PAYMENT_HOLD_MINUTES=0)
