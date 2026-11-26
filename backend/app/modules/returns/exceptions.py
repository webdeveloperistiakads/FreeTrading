"""Errors raised by returns.

Phase: 6
"""

from app.core.errors import AppError
from app.core.money import format_tk


class ReturnsError(AppError):
    """Base error for the returns module."""


class RefundNotFound(ReturnsError):
    def __init__(self) -> None:
        super().__init__("refund_not_found", "That refund does not exist.", 404)


class NotDelivered(ReturnsError):
    def __init__(self) -> None:
        super().__init__("not_delivered", "Only an item that was delivered can be refunded.", 409)


class NotReturned(ReturnsError):
    def __init__(self) -> None:
        super().__init__(
            "item_not_returned", "Confirm that the item came back before refunding it.", 409
        )


class TooMuch(ReturnsError):
    def __init__(self, qty_left: int, amount_left: int) -> None:
        super().__init__(
            "refund_too_large",
            f"At most {qty_left} units and {format_tk(amount_left)} can still be refunded "
            "for this item.",
            409,
            {"qty_left": qty_left, "amount_left_poisha": amount_left},
        )


class RefundClosed(ReturnsError):
    def __init__(self, status: str) -> None:
        super().__init__(
            "refund_closed", f"This refund is already {status}.", 409, {"status": status}
        )
