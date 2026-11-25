"""Errors raised by payments.

Phase: 4
"""

from app.core.errors import AppError


class PaymentsError(AppError):
    """Base error for the payments module."""
