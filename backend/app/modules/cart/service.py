"""Business rules for cart; the only place other modules may call.

Phase: 4
"""

from app.modules.cart.repository import CartRepository


class CartService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: CartRepository) -> None:
        self.repo = repo
