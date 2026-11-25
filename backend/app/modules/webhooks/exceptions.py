"""Errors raised by webhooks.

Phase: 5
"""

from app.core.errors import AppError


class WebhooksError(AppError):
    """Base error for the webhooks module."""
