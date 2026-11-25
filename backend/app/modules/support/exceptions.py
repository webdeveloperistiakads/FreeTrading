"""Errors raised by support.

Phase: 7
"""

from app.core.errors import AppError


class SupportError(AppError):
    """Base error for the support module."""
