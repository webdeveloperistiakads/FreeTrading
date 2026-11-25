"""Business rules for payments; the only place other modules may call.

Phase: 4
"""

from app.modules.payments.repository import PaymentsRepository


class PaymentsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: PaymentsRepository) -> None:
        self.repo = repo
