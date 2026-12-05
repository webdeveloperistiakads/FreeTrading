"""API tests for shipping.

Phase: 5
"""


def test_router_imports() -> None:
    from app.modules.shipping import router

    assert router.router is not None
