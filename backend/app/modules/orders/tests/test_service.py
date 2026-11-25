"""Business rule tests for orders.

Phase: 4
"""


def test_service_imports() -> None:
    from app.modules.orders import service

    assert service.OrdersService is not None
