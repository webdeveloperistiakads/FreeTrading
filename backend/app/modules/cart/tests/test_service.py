"""Business rule tests for cart.

Phase: 4
"""


def test_service_imports() -> None:
    from app.modules.cart import service

    assert service.CartService is not None
