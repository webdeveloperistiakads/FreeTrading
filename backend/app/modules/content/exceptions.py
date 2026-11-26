"""Errors raised by content.

Phase: 3
"""

from app.core.errors import AppError


class ContentError(AppError):
    """Base error for the content module."""


class PageNotFound(ContentError):
    def __init__(self, slug: str) -> None:
        super().__init__("page_not_found", "That page does not exist.", 404, {"slug": slug})
