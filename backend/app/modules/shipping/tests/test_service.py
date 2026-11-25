"""Business rule tests for shipping.

Phase: 5
"""


def test_service_imports() -> None:
    from app.modules.shipping import service

    assert service.ShippingService is not None
