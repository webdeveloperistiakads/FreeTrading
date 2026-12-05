"""Errors raised by cart.

Phase: 4
"""

import uuid

from app.core.errors import AppError


class CartError(AppError):
    """Base error for the cart module."""


class LoginRequired(CartError):
    """Guests have no cart: the site answers by opening the "Log in to continue" pop-up."""

    def __init__(self) -> None:
        super().__init__("login_required", "Log in to use your cart.", 401)


class CartItemNotFound(CartError):
    def __init__(self, item_id: uuid.UUID) -> None:
        super().__init__(
            "cart_item_not_found",
            "That item is not in your cart.",
            404,
            {"item_id": str(item_id)},
        )


class VariantNotFound(CartError):
    def __init__(self, variant_id: uuid.UUID) -> None:
        super().__init__(
            "product_not_found",
            "That product does not exist.",
            404,
            {"variant_id": str(variant_id)},
        )


class ItemInactive(CartError):
    def __init__(self, variant_id: uuid.UUID) -> None:
        super().__init__(
            "inactive",
            "This product is not for sale right now.",
            409,
            {"variant_id": str(variant_id)},
        )


class NotEnoughStock(CartError):
    def __init__(self, available: int) -> None:
        message = f"Only {available} left in stock." if available else "This item is out of stock."
        super().__init__("out_of_stock", message, 409, {"available": available})


class QuantityLimit(CartError):
    def __init__(self, maximum: int) -> None:
        super().__init__(
            "quantity_limit",
            f"You can order at most {maximum} of one item.",
            400,
            {"max_qty": maximum},
        )
