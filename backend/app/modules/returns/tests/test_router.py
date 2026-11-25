"""API tests for returns.

Phase: 7
"""


def test_router_imports() -> None:
    from app.modules.returns import router

    assert router.router is not None
