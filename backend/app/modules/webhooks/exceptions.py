"""Errors raised by webhooks.

Phase: 5
"""

from app.core.errors import AppError


class WebhooksError(AppError):
    """Base error for the webhooks module."""


class InvalidSignature(WebhooksError):
    def __init__(self) -> None:
        super().__init__("invalid_signature", "The webhook secret is wrong.", 401)


class InvalidWebhook(WebhooksError):
    def __init__(self, message: str = "The message must be a JSON object.") -> None:
        super().__init__("invalid_webhook", message, 400)
