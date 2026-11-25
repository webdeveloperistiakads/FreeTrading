"""API tests for auth.

Phase: 2
"""


def test_router_imports() -> None:
    from app.modules.auth import router

    assert router.router is not None
