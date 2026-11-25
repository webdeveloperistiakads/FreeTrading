"""Errors raised by auth.

Phase: 2
"""

from app.core.errors import AppError


class AuthError(AppError):
    """Base error for the auth module."""
