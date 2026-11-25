"""API tests for support.

Phase: 7
"""


def test_router_imports() -> None:
    from app.modules.support import router

    assert router.router is not None
