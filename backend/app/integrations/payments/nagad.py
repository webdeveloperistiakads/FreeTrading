"""Nagad online checkout, written against the shapes of its public integration notes.

Phase: 10

NEVER tried against Nagad: only against a pretend server in the tests. Nagad's documents are given to
merchants and differ between versions; check every path and field, above all the refund, which Nagad
enables per merchant, in their sandbox before turning payments on.

    initialize (encrypted and signed) -> complete -> the customer pays -> verify
"""

import base64
import json
import re
import secrets
from collections.abc import Mapping
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from app.core.config import get_settings
from app.integrations.payments.base import (
    Callback,
    CreatedPayment,
    PaymentError,
    PaymentOrder,
    PaymentProvider,
    ProviderStatus,
    RefundResult,
    poisha_from_text,
    taka_text,
)
from app.integrations.payments.http import call, id_from

CURRENCY_BDT = "050"
HEADERS = {
    "X-KM-Api-Version": "v-0.2.0",
    "X-KM-IP-V4": "127.0.0.1",
    "X-KM-Client-Type": "PC_WEB",
}


def _der(text: str) -> bytes:
    body = "".join(line for line in text.strip().splitlines() if not line.startswith("-----"))
    return base64.b64decode(body)


def _private_key(text: str) -> rsa.RSAPrivateKey:
    try:
        key = serialization.load_der_private_key(_der(text), password=None)
    except ValueError as exc:
        raise PaymentError("NAGAD_MERCHANT_PRIVATE_KEY is not a usable key.") from exc
    if not isinstance(key, rsa.RSAPrivateKey):
        raise PaymentError("NAGAD_MERCHANT_PRIVATE_KEY is not an RSA key.")
    return key


def _public_key(text: str) -> rsa.RSAPublicKey:
    try:
        key = serialization.load_der_public_key(_der(text))
    except ValueError as exc:
        raise PaymentError("NAGAD_PG_PUBLIC_KEY is not a usable key.") from exc
    if not isinstance(key, rsa.RSAPublicKey):
        raise PaymentError("NAGAD_PG_PUBLIC_KEY is not an RSA key.")
    return key


class NagadProvider(PaymentProvider):
    name = "nagad"

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.settings = get_settings()
        self.transport = transport

    def _seal(self, data: dict[str, str]) -> dict[str, str]:
        """Encrypted for Nagad, signed by us."""
        plain = json.dumps(data, separators=(",", ":")).encode()
        encrypted = _public_key(self.settings.NAGAD_PG_PUBLIC_KEY).encrypt(
            plain, padding.PKCS1v15()
        )
        signature = _private_key(self.settings.NAGAD_MERCHANT_PRIVATE_KEY).sign(
            plain, padding.PKCS1v15(), hashes.SHA256()
        )
        return {
            "sensitiveData": base64.b64encode(encrypted).decode(),
            "signature": base64.b64encode(signature).decode(),
        }

    def _open(self, answer: dict[str, Any]) -> dict[str, Any]:
        """Decrypt Nagad's answer and check that Nagad signed it."""
        try:
            sealed = base64.b64decode(str(answer["sensitiveData"]))
            signature = base64.b64decode(str(answer["signature"]))
            plain = _private_key(self.settings.NAGAD_MERCHANT_PRIVATE_KEY).decrypt(
                sealed, padding.PKCS1v15()
            )
            _public_key(self.settings.NAGAD_PG_PUBLIC_KEY).verify(
                signature, plain, padding.PKCS1v15(), hashes.SHA256()
            )
            data = json.loads(plain)
        except (KeyError, ValueError, InvalidSignature):
            raise PaymentError("Nagad's answer could not be checked.") from None
        if not isinstance(data, dict):
            raise PaymentError("Nagad's answer could not be checked.")
        return data

    async def _call(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        url = f"{self.settings.NAGAD_BASE_URL.rstrip('/')}{path}"
        return await call(
            "Nagad", method, url, headers=HEADERS, payload=body, transport=self.transport
        )

    @staticmethod
    def _now() -> str:
        return datetime.now(ZoneInfo(get_settings().TIMEZONE)).strftime("%Y%m%d%H%M%S")

    async def create_payment(
        self, order: PaymentOrder, amount_poisha: int, return_url: str
    ) -> CreatedPayment:
        merchant = self.settings.NAGAD_MERCHANT_ID
        # Nagad takes 20 letters and digits, new for every attempt
        order_id = re.sub(r"[^A-Za-z0-9]", "", order.number)[:12] + order.reference[:8]
        moment, challenge = self._now(), secrets.token_hex(20)
        first = self._open(
            await self._call(
                "POST",
                f"/check-out/initialize/{merchant}/{order_id}",
                {
                    "dateTime": moment,
                    **self._seal(
                        {
                            "merchantId": merchant,
                            "datetime": moment,
                            "orderId": order_id,
                            "challenge": challenge,
                        }
                    ),
                },
            )
        )
        reference, answer_challenge = first.get("paymentReferenceId"), first.get("challenge")
        if not reference or not answer_challenge:
            raise PaymentError("Nagad did not start the payment.")
        second = await self._call(
            "POST",
            f"/check-out/complete/{reference}",
            {
                "merchantCallbackURL": return_url,
                **self._seal(
                    {
                        "merchantId": merchant,
                        "orderId": order_id,
                        "currencyCode": CURRENCY_BDT,
                        "amount": taka_text(amount_poisha),
                        "challenge": str(answer_challenge),
                    }
                ),
            },
        )
        url = second.get("callBackUrl")
        if second.get("status") != "Success" or not url:
            raise PaymentError("Nagad did not start the payment.")
        return CreatedPayment(str(url), str(reference))

    async def _status(self, payment_id: str) -> dict[str, Any]:
        return await self._call("GET", f"/verify/payment/{payment_id}")

    async def verify(self, provider_payment_id: str) -> ProviderStatus:
        answer = await self._status(provider_payment_id)
        status = answer.get("status")
        if status == "Success":
            return ProviderStatus(
                "paid",
                poisha_from_text(answer.get("amount")),
                str(answer.get("issuerPaymentRefNo") or ""),
            )
        if status in ("Ready", "OTPSent", "InProgress", "Initiated"):
            return ProviderStatus("pending")
        if status in ("Aborted", "Cancelled"):
            return ProviderStatus("cancelled")
        if status in ("Failed", "Fraud", "Expired"):
            return ProviderStatus("failed")
        raise PaymentError("Nagad gave an answer we do not know.")

    async def refund(
        self, provider_payment_id: str, amount_poisha: int, *, reference: str = ""
    ) -> RefundResult:
        paid = await self._status(provider_payment_id)
        original = poisha_from_text(paid.get("amount"))
        if paid.get("status") != "Success" or original is None:
            raise PaymentError("Nagad shows no payment to refund.")
        merchant = self.settings.NAGAD_MERCHANT_ID
        answer = await self._call(
            "POST",
            f"/purchase/refund?paymentRefId={provider_payment_id}",
            self._seal(
                {
                    "merchantId": merchant,
                    "originalRequestDate": str(paid.get("orderDateTime") or self._now())[:8],
                    "originalAmount": taka_text(original),
                    "cancelAmount": taka_text(amount_poisha),
                    "referenceNo": re.sub(r"[^A-Za-z0-9]", "", reference)[-20:] or "refund",
                    "referenceMessage": "refund",
                }
            ),
        )
        refund_ref = answer.get("cancelIssuerRefNo")
        if answer.get("status") != "Success" or not refund_ref:
            raise PaymentError("Nagad did not refund.")
        return RefundResult(str(refund_ref))

    def parse_callback(
        self, headers: Mapping[str, str], query: Mapping[str, str], body: bytes
    ) -> Callback | None:
        payment_id = id_from(query, body, "payment_ref_id")
        return Callback(payment_id) if payment_id else None
