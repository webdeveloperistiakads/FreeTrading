"""Business rule tests for pharmacy.

Phase: 7
"""


def test_service_imports() -> None:
    from app.modules.pharmacy import service

    assert service.PharmacyService is not None
