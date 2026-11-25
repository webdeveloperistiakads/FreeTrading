"""API tests for users.

Phase: 2
"""


def test_router_imports() -> None:
    from app.modules.users import router

    assert router.router is not None
