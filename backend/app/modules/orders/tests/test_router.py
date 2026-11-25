"""API tests for orders.

Phase: 4
"""


def test_router_imports() -> None:
    from app.modules.orders import router

    assert router.router is not None
