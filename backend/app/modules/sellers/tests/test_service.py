"""Business rule tests for sellers.

Phase: 5
"""


def test_service_imports() -> None:
    from app.modules.sellers import service

    assert service.SellersService is not None
