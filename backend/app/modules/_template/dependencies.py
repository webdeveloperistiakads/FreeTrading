"""FastAPI dependencies specific to _template.

Phase: n/a
"""

from app.api.deps import DbSession
from app.modules._template.repository import TemplateRepository
from app.modules._template.service import TemplateService


def get__template_service(session: DbSession) -> TemplateService:
    return TemplateService(TemplateRepository(session))
