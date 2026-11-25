"""Business rule tests for webhooks.

Phase: 5
"""


def test_service_imports() -> None:
    from app.modules.webhooks import service

    assert service.WebhooksService is not None
