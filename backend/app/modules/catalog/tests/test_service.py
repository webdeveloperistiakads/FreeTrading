"""Business rule tests for catalog.

Phase: 3
"""


def test_service_imports() -> None:
    from app.modules.catalog import service

    assert service.CatalogService is not None
