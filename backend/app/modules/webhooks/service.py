"""Business rules for webhooks; the only place other modules may call.

Phase: 1 (the inbox), 5 (courier webhooks)

A webhook is checked, saved and answered at once; a task processes it afterwards. The same message
sent twice is saved, and so processed, only once. A message with a wrong secret is refused and not
saved (a saved copy would block the real one).
"""

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta

from app.core import events
from app.integrations.couriers import get_webhook_reader
from app.modules.shipping.service import ShipmentsService
from app.modules.webhooks.exceptions import InvalidSignature, InvalidWebhook
from app.modules.webhooks.models import WebhookInbox
from app.modules.webhooks.repository import WebhooksRepository

WEBHOOK_RECEIVED = "webhook_received"
MAX_BODY_BYTES = 64 * 1024
_PRIVATE_HEADERS = {"authorization", "cookie", "proxy-authorization"}
# These prove who sent the message: they are secrets and are never stored.
_SECRET_HEADERS = {"x-pathao-signature", "x-redx-secret"}


def clean_headers(headers: dict[str, str]) -> dict[str, str]:
    """Keep headers for debugging but drop credentials and shared secrets."""
    hidden = _PRIVATE_HEADERS | _SECRET_HEADERS
    return {k.lower(): v for k, v in headers.items() if k.lower() not in hidden}


class WebhooksService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: WebhooksRepository, shipments: ShipmentsService | None = None) -> None:
        self.repo = repo
        self.shipments = shipments

    async def receive(
        self,
        *,
        provider: str,
        event_id: str,
        headers: dict[str, str],
        body: str,
        signature_ok: bool,
    ) -> WebhookInbox | None:
        """Store a webhook before doing anything with it.

        Returns the new inbox row, or None for a duplicate event (the caller still answers 200).
        """
        return await self.repo.add_if_new(
            provider=provider,
            event_id=event_id,
            headers=clean_headers(headers),
            body=body,
            signature_ok=signature_ok,
        )

    async def receive_courier(
        self,
        provider: str,
        headers: dict[str, str],
        query: dict[str, str],
        body: bytes,
    ) -> bool:
        """Check the secret (401), save the message and queue it. False for a repeat."""
        lowered = {k.lower(): v for k, v in headers.items()}
        if not get_webhook_reader(provider).verify_webhook(lowered, query):
            raise InvalidSignature
        if len(body) > MAX_BODY_BYTES:
            raise InvalidWebhook("The message is too large.")
        try:
            text = body.decode("utf-8")
            if not isinstance(json.loads(text), dict) or "\x00" in text:
                raise InvalidWebhook
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise InvalidWebhook from exc
        row = await self.receive(
            provider=provider,
            # providers send no event id: an identical message is the same event
            event_id=hashlib.sha256(body).hexdigest(),
            headers=lowered,
            body=text,
            signature_ok=True,
        )
        if row is None:
            return False
        await events.publish(WEBHOOK_RECEIVED, {"inbox_id": str(row.id)})
        return True

    async def process(self, inbox_id: uuid.UUID) -> str:
        """Apply one saved message: "processed", "failed", or "skipped" if already done."""
        assert self.shipments is not None  # noqa: S101
        row = await self.repo.lock(inbox_id)
        if row is None or row.status == "processed" or not row.signature_ok:
            return "skipped"
        try:
            update = get_webhook_reader(row.provider).parse_webhook(json.loads(row.body))
            if update is None:
                await self.mark_failed(row.id, "The message names no parcel or status.")
                return "failed"
            async with self.repo.savepoint():
                await self.shipments.apply_update(row.provider, update)
        except Exception as exc:
            await self.mark_failed(row.id, f"{type(exc).__name__}: {exc}")
            return "failed"
        await self.mark_processed(row.id)
        return "processed"

    async def waiting(self, older_than: timedelta = timedelta(minutes=5)) -> list[uuid.UUID]:
        """Saved messages nobody processed (their task was lost)."""
        cutoff = datetime.now(UTC) - older_than
        return [r.id for r in await self.repo.list_pending() if r.created_at < cutoff]

    async def mark_processed(self, inbox_id: uuid.UUID) -> None:
        row = await self.repo.get(inbox_id)
        if row is not None:
            row.status, row.error, row.processed_at = "processed", None, datetime.now(UTC)
            row.attempts += 1

    async def mark_failed(self, inbox_id: uuid.UUID, error: str) -> None:
        row = await self.repo.get(inbox_id)
        if row is not None:
            row.status, row.error = "failed", error[:2000]
            row.attempts += 1
