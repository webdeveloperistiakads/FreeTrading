"""API tests for locations.

Phase: 1
"""


def test_router_imports() -> None:
    from app.modules.locations import router

    assert router.router is not None
