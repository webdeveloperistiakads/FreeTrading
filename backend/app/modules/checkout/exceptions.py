"""Errors raised by checkout.

Phase: 4
"""

from app.core.errors import AppError


class CheckoutError(AppError):
    """Base error for the checkout module."""
