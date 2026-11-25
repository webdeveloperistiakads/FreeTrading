"""Errors raised by orders.

Phase: 4
"""

from app.core.errors import AppError


class OrdersError(AppError):
    """Base error for the orders module."""
