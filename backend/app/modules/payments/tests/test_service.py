"""Business rule tests for payments.

Phase: 4
"""


def test_service_imports() -> None:
    from app.modules.payments import service

    assert service.PaymentsService is not None
