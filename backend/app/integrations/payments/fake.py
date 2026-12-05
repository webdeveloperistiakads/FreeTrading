"""A pretend payment company for development and tests.

Phase: 10

Its books are kept in Redis, so the API and the worker see the same ones. The pay page
(/api/v1/webhooks/fake-pay/...) lets a tester choose what happens. Never used in production.
"""

import json
import secrets
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from app.core.config import get_settings
from app.core.redis import get_redis
from app.integrations.payments.base import (
    Callback,
    CreatedPayment,
    PaymentError,
    PaymentOrder,
    PaymentProvider,
    ProviderRecord,
    ProviderState,
    ProviderStatus,
    RefundResult,
)

KEY = "fakepay:"
INDEX = "fakepay:index"
KEEP_SECONDS = 30 * 24 * 3600


async def _read(payment_id: str) -> dict[str, Any] | None:
    raw = await get_redis().get(KEY + payment_id)
    return json.loads(raw) if raw else None


async def _write(payment_id: str, record: dict[str, Any]) -> None:
    await get_redis().set(KEY + payment_id, json.dumps(record), ex=KEEP_SECONDS)


def _status(record: dict[str, Any]) -> ProviderStatus:
    return ProviderStatus(
        state=record["state"],
        amount_poisha=record["paid"],
        reference=record["trx"],
        refunded_poisha=sum(record["refunds"].values()),
    )


class FakePaymentProvider(PaymentProvider):
    name = "fake"

    async def create_payment(
        self, order: PaymentOrder, amount_poisha: int, return_url: str
    ) -> CreatedPayment:
        payment_id = "FAKE" + secrets.token_hex(12)
        await _write(
            payment_id,
            {
                "number": order.number,
                "amount": amount_poisha,
                "return_url": return_url,
                "state": "pending",
                "paid": None,
                "trx": None,
                "refunds": {},
                "created": datetime.now(UTC).isoformat(),
            },
        )
        await get_redis().sadd(INDEX, payment_id)
        await get_redis().expire(INDEX, KEEP_SECONDS)
        base = get_settings().API_BASE_URL.rstrip("/")
        return CreatedPayment(f"{base}/api/v1/webhooks/fake-pay/{payment_id}", payment_id)

    async def verify(self, provider_payment_id: str) -> ProviderStatus:
        record = await _read(provider_payment_id)
        if record is None:
            raise PaymentError("The fake provider does not know this payment.")
        return _status(record)

    async def refund(
        self, provider_payment_id: str, amount_poisha: int, *, reference: str = ""
    ) -> RefundResult:
        record = await _read(provider_payment_id)
        if record is None or record["state"] != "paid":
            raise PaymentError("Only a paid payment can be refunded.")
        key = reference or secrets.token_hex(8)
        # the same reference again is the same refund: no money moves twice
        if key not in record["refunds"]:
            if sum(record["refunds"].values()) + amount_poisha > record["paid"]:
                raise PaymentError("The refund is more than what was paid.")
            record["refunds"][key] = amount_poisha
            await _write(provider_payment_id, record)
        return RefundResult(f"FAKEREF-{key[-24:]}")

    def parse_callback(
        self, headers: Mapping[str, str], query: Mapping[str, str], body: bytes
    ) -> Callback | None:
        try:
            data = json.loads(body.decode("utf-8")) if body else dict(query)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        payment_id = data.get("paymentID") if isinstance(data, dict) else None
        return Callback(payment_id) if isinstance(payment_id, str) and payment_id else None

    async def list_payments(self, since: datetime) -> list[ProviderRecord] | None:
        found = []
        members = await get_redis().smembers(INDEX)
        for payment_id in sorted(str(m) for m in members):
            record = await _read(payment_id)
            if record and datetime.fromisoformat(record["created"]) >= since:
                found.append(ProviderRecord(payment_id, _status(record)))
        return found

    # ------------------------------------------------------------------ the tester's side
    async def page_data(self, payment_id: str) -> dict[str, Any] | None:
        return await _read(payment_id)

    async def decide(
        self, payment_id: str, state: ProviderState, paid_poisha: int | None = None
    ) -> dict[str, Any] | None:
        """What the tester pressed. A payment that is already paid stays paid."""
        record = await _read(payment_id)
        if record is None:
            return None
        if record["state"] != "paid":
            record["state"] = state
            if state == "paid":
                record["paid"] = record["amount"] if paid_poisha is None else paid_poisha
                record["trx"] = "TRX" + secrets.token_hex(5).upper()
            await _write(payment_id, record)
        return record
