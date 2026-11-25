"""Business rule tests for users.

Phase: 2
"""


def test_service_imports() -> None:
    from app.modules.users import service

    assert service.UsersService is not None
