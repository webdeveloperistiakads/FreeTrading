"""Business rule tests for search.

Phase: 3
"""


def test_service_imports() -> None:
    from app.modules.search import service

    assert service.SearchService is not None
