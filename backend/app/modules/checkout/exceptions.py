"""Errors raised by checkout.

Phase: 4
"""

from typing import Any

from app.core.errors import AppError


class CheckoutError(AppError):
    """Base error for the checkout module."""


class CartEmpty(CheckoutError):
    def __init__(self) -> None:
        super().__init__("cart_empty", "Your cart is empty.", 400)


class TotalChanged(CheckoutError):
    def __init__(self, quote: dict[str, Any]) -> None:
        super().__init__(
            "total_changed",
            f"The total changed to {quote['total_display']}. Check it and place the order again.",
            409,
            {"quote": quote},
        )


class CannotPlace(CheckoutError):
    """The first problem that blocks the order is the error; details carry the whole quote."""

    def __init__(self, code: str, message: str, quote: dict[str, Any]) -> None:
        super().__init__(code, message, 409, {"problems": quote["problems"], "quote": quote})
