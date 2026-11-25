"""Errors raised by pharmacy.

Phase: 7
"""

from app.core.errors import AppError


class PharmacyError(AppError):
    """Base error for the pharmacy module."""
