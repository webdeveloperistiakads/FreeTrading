"""Business rule tests for promotions.

Phase: 3
"""


def test_service_imports() -> None:
    from app.modules.promotions import service

    assert service.PromotionsService is not None
