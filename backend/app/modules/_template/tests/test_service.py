"""Business rule tests for _template.

Phase: n/a
"""


def test_service_imports() -> None:
    from app.modules._template import service

    assert service.TemplateService is not None
