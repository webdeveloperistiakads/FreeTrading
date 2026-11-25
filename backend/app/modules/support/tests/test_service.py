"""Business rule tests for support.

Phase: 7
"""


def test_service_imports() -> None:
    from app.modules.support import service

    assert service.SupportService is not None
