"""bKash Tokenized Checkout, written against the shapes of its public documentation.

Phase: 10

NEVER tried against bKash: only against a pretend server in the tests. Check every path and field in
bKash's sandbox before turning payments on.

    grant token  -> create (customer pays at bkashURL) -> execute -> status -> refund
"""

from collections.abc import Mapping
from typing import Any

import httpx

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

PATH = "/tokenized/checkout"


class BkashProvider(PaymentProvider):
    name = "bkash"

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.settings = get_settings()
        self.transport = transport
        self._token = ""  # nosec B105 (filled by the token request)

    async def _post(
        self, path: str, body: dict[str, Any], headers: dict[str, str]
    ) -> dict[str, Any]:
        url = f"{self.settings.BKASH_BASE_URL.rstrip('/')}{PATH}{path}"
        return await call(
            "bKash", "POST", url, headers=headers, payload=body, transport=self.transport
        )

    async def _headers(self) -> dict[str, str]:
        if not self._token:
            s = self.settings
            answer = await self._post(
                "/token/grant",
                {"app_key": s.BKASH_APP_KEY, "app_secret": s.BKASH_APP_SECRET},
                {"username": s.BKASH_USERNAME, "password": s.BKASH_PASSWORD},
            )
            self._token = str(answer.get("id_token") or "")
            if not self._token:
                raise PaymentError("bKash gave no access token.")
        return {"authorization": self._token, "x-app-key": self.settings.BKASH_APP_KEY}

    async def create_payment(
        self, order: PaymentOrder, amount_poisha: int, return_url: str
    ) -> CreatedPayment:
        answer = await self._post(
            "/create",
            {
                "mode": "0011",
                "payerReference": order.customer_phone[-11:],
                "callbackURL": return_url,
                "amount": taka_text(amount_poisha),
                "currency": "BDT",
                "intent": "sale",
                "merchantInvoiceNumber": order.reference,
            },
            await self._headers(),
        )
        payment_id, url = answer.get("paymentID"), answer.get("bkashURL")
        if answer.get("statusCode") != "0000" or not payment_id or not url:
            raise PaymentError(f"bKash did not start the payment ({answer.get('statusCode')}).")
        return CreatedPayment(str(url), str(payment_id))

    async def _query(self, payment_id: str) -> dict[str, Any]:
        return await self._post("/payment/status", {"paymentID": payment_id}, await self._headers())

    async def verify(self, provider_payment_id: str) -> ProviderStatus:
        answer = await self._query(provider_payment_id)
        if (
            answer.get("transactionStatus") == "Initiated"
            and answer.get("userVerificationStatus") == "Complete"
        ):
            # the customer confirmed with their PIN: the money moves only when we execute
            await self._post("/execute", {"paymentID": provider_payment_id}, await self._headers())
            answer = await self._query(provider_payment_id)
        status = answer.get("transactionStatus")
        if status == "Completed":
            return ProviderStatus(
                "paid", poisha_from_text(answer.get("amount")), str(answer.get("trxID") or "")
            )
        if status in ("Initiated", "Pending Authorized"):
            return ProviderStatus("pending")
        if status == "Cancelled":
            return ProviderStatus("cancelled")
        if status in ("Declined", "Expired", "Failed"):
            return ProviderStatus("failed")
        raise PaymentError(f"bKash gave an answer we do not know ({answer.get('statusCode')}).")

    async def refund(
        self, provider_payment_id: str, amount_poisha: int, *, reference: str = ""
    ) -> RefundResult:
        paid = await self._query(provider_payment_id)
        trx = paid.get("trxID")
        if not trx:
            raise PaymentError("bKash shows no transaction to refund.")
        answer = await self._post(
            "/payment/refund",
            {
                "paymentID": provider_payment_id,
                "trxID": trx,
                "amount": taka_text(amount_poisha),
                "sku": reference[:50] or "order",
                "reason": "refund",
            },
            await self._headers(),
        )
        refund_trx = answer.get("refundTrxID")
        if not refund_trx:
            raise PaymentError(f"bKash did not refund ({answer.get('statusCode')}).")
        return RefundResult(str(refund_trx))

    def parse_callback(
        self, headers: Mapping[str, str], query: Mapping[str, str], body: bytes
    ) -> Callback | None:
        payment_id = id_from(query, body, "paymentID")
        return Callback(payment_id) if payment_id else None
