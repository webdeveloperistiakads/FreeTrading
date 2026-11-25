"""API tests for checkout.

Phase: 4
"""


def test_router_imports() -> None:
    from app.modules.checkout import router

    assert router.router is not None
