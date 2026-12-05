"""API tests for content.

Phase: 3
"""


def test_router_imports() -> None:
    from app.modules.content import router

    assert router.router is not None
