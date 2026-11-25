"""Business rules for invoices; the only place other modules may call.

Phase: 4
"""

from app.modules.invoices.repository import InvoicesRepository


class InvoicesService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: InvoicesRepository) -> None:
        self.repo = repo
