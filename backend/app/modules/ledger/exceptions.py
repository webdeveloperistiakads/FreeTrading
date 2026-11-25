"""Errors raised by ledger.

Phase: 6
"""

from app.core.errors import AppError


class LedgerError(AppError):
    """Base error for the ledger module."""
