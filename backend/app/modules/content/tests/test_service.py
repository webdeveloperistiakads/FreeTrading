"""Business rule tests for content.

Phase: 3
"""


def test_service_imports() -> None:
    from app.modules.content import service

    assert service.ContentService is not None
