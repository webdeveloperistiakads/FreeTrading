"""Business rule tests for notifications.

Phase: 4
"""


def test_service_imports() -> None:
    from app.modules.notifications import service

    assert service.NotificationsService is not None
