"""API tests for sellers.

Phase: 5
"""


def test_router_imports() -> None:
    from app.modules.sellers import router

    assert router.router is not None
