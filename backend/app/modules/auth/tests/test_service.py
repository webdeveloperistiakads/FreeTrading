"""Business rule tests for auth.

Phase: 2
"""


def test_service_imports() -> None:
    from app.modules.auth import service

    assert service.AuthService is not None
