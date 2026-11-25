"""API tests for pharmacy.

Phase: 7
"""


def test_router_imports() -> None:
    from app.modules.pharmacy import router

    assert router.router is not None
