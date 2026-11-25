"""Business rules for webhooks; the only place other modules may call.

Phase: 5
"""

from app.modules.webhooks.repository import WebhooksRepository


class WebhooksService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: WebhooksRepository) -> None:
        self.repo = repo
