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


class ReferenceNeeded(ReturnsError):
    def __init__(self) -> None:
        super().__init__(
            "reference_needed", "Give the reference of the payment you sent by hand.", 422
        )


class RefundClosed(ReturnsError):
    def __init__(self, status: str) -> None:
        super().__init__(
            "refund_closed", f"This refund is already {status}.", 409, {"status": status}
        )


class ReturnNotFound(ReturnsError):
    def __init__(self) -> None:
        super().__init__("return_not_found", "That return does not exist.", 404)


class ItemNotDelivered(ReturnsError):
    def __init__(self) -> None:
        super().__init__(
            "not_delivered", "Only items of your delivered orders can be returned.", 409
        )


class WindowClosed(ReturnsError):
    def __init__(self, days: int) -> None:
        super().__init__(
            "return_window_closed",
            f"The {days} day return window for this item has closed.",
            409,
            {"days": days},
        )


class NotReturnable(ReturnsError):
    def __init__(self, message: str = "This item cannot be returned for that reason.") -> None:
        super().__init__("not_returnable", message, 409)


class PhotosRequired(ReturnsError):
    def __init__(self) -> None:
        super().__init__("photos_required", "Add at least one photo of the problem.", 400)


class QtyNotAvailable(ReturnsError):
    def __init__(self, left: int) -> None:
        super().__init__(
            "return_quantity",
            f"Only {left} of this item can still be returned.",
            409,
            {"left": left},
        )


class WrongReturnState(ReturnsError):
    def __init__(self, status: str) -> None:
        super().__init__(
            "wrong_return_state",
            f"That cannot be done while the return is {status.replace('_', ' ')}.",
            409,
            {"status": status},
        )


class SellerTimeOver(ReturnsError):
    def __init__(self) -> None:
        super().__init__(
            "seller_time_over", "The 48 hours are over: Freya decides this return now.", 409
        )


class SellerStillDeciding(ReturnsError):
    def __init__(self) -> None:
        super().__init__("seller_still_deciding", "The shop has 48 hours to decide first.", 409)


class RefundOfReturn(ReturnsError):
    def __init__(self) -> None:
        super().__init__(
            "refund_of_return",
            "The goods of this refund came back, so it has to be paid.",
            409,
        )
