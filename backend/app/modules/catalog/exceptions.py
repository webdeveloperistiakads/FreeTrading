"""Errors raised by catalog.

Phase: 3
"""

from app.core.errors import AppError


class CatalogError(AppError):
    """Base error for the catalog module."""
