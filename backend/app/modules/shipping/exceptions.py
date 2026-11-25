"""Errors raised by shipping.

Phase: 5
"""

from app.core.errors import AppError


class ShippingError(AppError):
    """Base error for the shipping module."""
