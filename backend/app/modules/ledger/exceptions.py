"""Errors raised by ledger.

Phase: 6
"""

from app.core.errors import AppError


class LedgerError(AppError):
    """Base error for the ledger module."""


class PayoutNotFound(LedgerError):
    def __init__(self) -> None:
        super().__init__("payout_not_found", "That payout does not exist.", 404)


class InvalidPayoutMove(LedgerError):
    def __init__(self, current: str, wanted: str) -> None:
        super().__init__(
            "invalid_payout_move",
            f"A payout that is {current} cannot become {wanted}.",
            409,
            {"from": current, "to": wanted},
        )


class ZeroAdjustment(LedgerError):
    def __init__(self) -> None:
        super().__init__("zero_adjustment", "The amount cannot be zero.", 400)


class StatementUnavailable(LedgerError):
    def __init__(self) -> None:
        super().__init__(
            "pdf_unavailable", "We could not make the statement just now. Try again.", 503
        )
