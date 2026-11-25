"""Errors raised by invoices.

Phase: 4
"""

from app.core.errors import AppError


class InvoicesError(AppError):
    """Base error for the invoices module."""
