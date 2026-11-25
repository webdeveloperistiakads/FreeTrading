"""API tests for notifications.

Phase: 4
"""


def test_router_imports() -> None:
    from app.modules.notifications import router

    assert router.router is not None
