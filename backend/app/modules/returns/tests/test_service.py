"""Business rule tests for returns.

Phase: 7
"""


def test_service_imports() -> None:
    from app.modules.returns import service

    assert service.ReturnsService is not None
