"""API tests for _template.

Phase: n/a
"""


def test_router_imports() -> None:
    from app.modules._template import router

    assert router.router is not None
