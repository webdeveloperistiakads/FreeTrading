"""Errors raised by orders.

Phase: 4
"""

from app.core.errors import AppError


class OrdersError(AppError):
    """Base error for the orders module."""


class OrderNotFound(OrdersError):
    def __init__(self) -> None:
        super().__init__("order_not_found", "We could not find that order.", 404)


class NotCancellable(OrdersError):
    def __init__(self, message: str = "This order can no longer be cancelled.") -> None:
        super().__init__("not_cancellable", message, 409)


class OrderNumberUnavailable(OrdersError):
    def __init__(self) -> None:
        super().__init__("service_unavailable", "Please try again in a moment.", 503)


class AwaitingPayment(OrdersError):
    def __init__(self) -> None:
        super().__init__(
            "awaiting_payment",
            "This order is not paid yet. It can only be paid or cancelled.",
            409,
        )
