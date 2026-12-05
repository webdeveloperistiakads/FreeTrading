"""PDF renderer interface.

Phase: 4
"""

from abc import ABC, abstractmethod


class PdfRenderError(RuntimeError):
    """The PDF could not be made (missing system libraries, no browser, or a failed run)."""


class PdfRenderer(ABC):
    @abstractmethod
    async def render(self, html: str) -> bytes:
        """Turn a self-contained HTML document (fonts and pictures inline) into a PDF."""
