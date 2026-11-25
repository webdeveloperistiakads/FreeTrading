"""Errors raised by admin.

Phase: 6
"""

from app.core.errors import AppError


class AdminError(AppError):
    """Base error for the admin module."""
