"""API tests for payments.

Phase: 4
"""


def test_router_imports() -> None:
    from app.modules.payments import router

    assert router.router is not None
