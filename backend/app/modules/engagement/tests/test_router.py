"""API tests for engagement.

Phase: 7
"""


def test_router_imports() -> None:
    from app.modules.engagement import router

    assert router.router is not None
