"""API tests for admin.

Phase: 6
"""


def test_router_imports() -> None:
    from app.modules.admin import router

    assert router.router is not None
