"""API tests for cart.

Phase: 4
"""


def test_router_imports() -> None:
    from app.modules.cart import router

    assert router.router is not None
