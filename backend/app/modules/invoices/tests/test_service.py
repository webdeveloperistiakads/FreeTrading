"""Business rule tests for invoices.

Phase: 4
"""


def test_service_imports() -> None:
    from app.modules.invoices import service

    assert service.InvoicesService is not None
