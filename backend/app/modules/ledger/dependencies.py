"""FastAPI dependencies specific to ledger.

Phase: 6
"""

from app.api.deps import DbSession
from app.modules.ledger.repository import LedgerRepository
from app.modules.ledger.service import LedgerService


def get_ledger_service(session: DbSession) -> LedgerService:
    return LedgerService(LedgerRepository(session))
