"""FastAPI dependencies specific to invoices.

Phase: 4
"""

from app.api.deps import DbSession
from app.modules.invoices.repository import InvoicesRepository
from app.modules.invoices.service import InvoicesService


def build_invoices_service(session: DbSession) -> InvoicesService:
    return InvoicesService(InvoicesRepository(session))
