"""All database queries for _template.

Phase: n/a
"""

from sqlalchemy.ext.asyncio import AsyncSession


class TemplateRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
