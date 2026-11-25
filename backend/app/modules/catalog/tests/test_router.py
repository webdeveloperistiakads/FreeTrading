"""API tests for catalog.

Phase: 3
"""


def test_router_imports() -> None:
    from app.modules.catalog import router

    assert router.router is not None
