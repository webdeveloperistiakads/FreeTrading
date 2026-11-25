"""Errors raised by content.

Phase: 3
"""

from app.core.errors import AppError


class ContentError(AppError):
    """Base error for the content module."""
