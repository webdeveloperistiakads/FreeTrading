"""API tests for promotions.

Phase: 3
"""


def test_router_imports() -> None:
    from app.modules.promotions import router

    assert router.router is not None
