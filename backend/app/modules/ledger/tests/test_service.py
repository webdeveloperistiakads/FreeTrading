"""Business rule tests for ledger.

Phase: 6
"""


def test_service_imports() -> None:
    from app.modules.ledger import service

    assert service.LedgerService is not None
