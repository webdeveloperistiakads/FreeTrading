"""Errors raised by users.

Phase: 2
"""

from app.core.errors import AppError


class UsersError(AppError):
    """Base error for the users module."""
