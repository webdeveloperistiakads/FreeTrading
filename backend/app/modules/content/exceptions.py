"""Errors raised by content.

Phase: 3
"""

from app.core.errors import AppError


class ContentError(AppError):
    """Base error for the content module."""


class PageNotFound(ContentError):
    def __init__(self, slug: str) -> None:
        super().__init__("page_not_found", "That page does not exist.", 404, {"slug": slug})


class BannerNotFound(ContentError):
    def __init__(self) -> None:
        super().__init__("banner_not_found", "That banner does not exist.", 404)


class SectionNotFound(ContentError):
    def __init__(self) -> None:
        super().__init__("section_not_found", "That home page section does not exist.", 404)


class InvalidContent(ContentError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_content", message, 400)
