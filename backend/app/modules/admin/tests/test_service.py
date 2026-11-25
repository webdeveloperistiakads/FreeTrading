"""Business rule tests for admin.

Phase: 6
"""


def test_service_imports() -> None:
    from app.modules.admin import service

    assert service.AdminService is not None
