"""API tests for webhooks.

Phase: 5
"""


def test_router_imports() -> None:
    from app.modules.webhooks import router

    assert router.router is not None
