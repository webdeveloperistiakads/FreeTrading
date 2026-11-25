"""API tests for invoices.

Phase: 4
"""


def test_router_imports() -> None:
    from app.modules.invoices import router

    assert router.router is not None
