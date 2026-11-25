"""Business rule tests for checkout.

Phase: 4
"""


def test_service_imports() -> None:
    from app.modules.checkout import service

    assert service.CheckoutService is not None
