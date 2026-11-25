"""Business rules for webhooks; the only place other modules may call.

Phase: 1
"""

import uuid
from datetime import UTC, datetime

from app.modules.webhooks.models import WebhookInbox
from app.modules.webhooks.repository import WebhooksRepository

_PRIVATE_HEADERS = {"authorization", "cookie", "proxy-authorization"}


def clean_headers(headers: dict[str, str]) -> dict[str, str]:
    """Keep headers for debugging but drop credentials. Signature headers are kept."""
    return {k.lower(): v for k, v in headers.items() if k.lower() not in _PRIVATE_HEADERS}


class WebhooksService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: WebhooksRepository) -> None:
        self.repo = repo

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
        Rows with a bad signature are stored but never processed.
        """
        return await self.repo.add_if_new(
            provider=provider,
            event_id=event_id,
            headers=clean_headers(headers),
            body=body,
            signature_ok=signature_ok,
        )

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
