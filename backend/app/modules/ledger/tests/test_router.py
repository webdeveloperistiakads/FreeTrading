"""API tests for ledger.

Phase: 6
"""


def test_router_imports() -> None:
    from app.modules.ledger import router

    assert router.router is not None
