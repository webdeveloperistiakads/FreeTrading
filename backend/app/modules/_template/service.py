"""Business rules for _template; the only place other modules may call.

Phase: n/a
"""

from app.modules._template.repository import TemplateRepository


class TemplateService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: TemplateRepository) -> None:
        self.repo = repo
