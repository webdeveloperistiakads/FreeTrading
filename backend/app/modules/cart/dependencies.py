"""FastAPI dependencies specific to cart.

Phase: 4
"""

from app.api.deps import DbSession
from app.modules.cart.repository import CartRepository
from app.modules.cart.service import CartService


def get_cart_service(session: DbSession) -> CartService:
    return CartService(CartRepository(session))
