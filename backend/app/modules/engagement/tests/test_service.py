"""Business rule tests for engagement.

Phase: 7
"""


def test_service_imports() -> None:
    from app.modules.engagement import service

    assert service.EngagementService is not None
