"""PDF rendering and the renderer factory (PDF_RENDERER: auto, weasyprint, chromium, fake).

Phase: 4
"""

from app.core.config import get_settings
from app.integrations.pdf.base import PdfRenderer, PdfRenderError
from app.integrations.pdf.chromium import ChromiumRenderer
from app.integrations.pdf.fake import FakePdfRenderer
from app.integrations.pdf.weasy import WeasyPrintRenderer, weasyprint_available

__all__ = ["PdfRenderError", "PdfRenderer", "get_pdf_renderer", "set_pdf_renderer"]

_override: PdfRenderer | None = None


def set_pdf_renderer(renderer: PdfRenderer | None) -> None:
    """For tests: use this renderer everywhere."""
    global _override
    _override = renderer


def get_pdf_renderer() -> PdfRenderer:
    if _override is not None:
        return _override
    wanted = get_settings().PDF_RENDERER
    if wanted == "fake":
        return FakePdfRenderer()
    if wanted == "chromium":
        return ChromiumRenderer()
    if wanted == "weasyprint" or weasyprint_available():
        return WeasyPrintRenderer()
    if get_settings().ENV == "development":
        return ChromiumRenderer()
    return WeasyPrintRenderer()  # fails loudly: production must have the libraries
