"""WeasyPrint: the production PDF renderer (needs the Pango libraries, installed in the Docker
images).

Phase: 4
"""

import asyncio
import importlib
from functools import lru_cache
from typing import Any

from app.integrations.pdf.base import PdfRenderer, PdfRenderError


def _load() -> Any:
    """Imported only when used: on a machine without Pango the import itself fails (OSError)."""
    return importlib.import_module("weasyprint")


@lru_cache
def weasyprint_available() -> bool:
    """Asked once per process: a failed import prints a long warning."""
    try:
        _load()
    except (ImportError, OSError):
        return False
    return True


def _no_fetch(url: str, *args: Any, **kwargs: Any) -> Any:
    """The invoice carries everything inline. Never let a rendered document reach out."""
    if url.startswith("data:"):
        return _load().default_url_fetcher(url, *args, **kwargs)
    raise ValueError(f"blocked: {url}")


class WeasyPrintRenderer(PdfRenderer):
    async def render(self, html: str) -> bytes:
        def work() -> bytes:
            try:
                data: bytes = _load().HTML(string=html, url_fetcher=_no_fetch).write_pdf()
            except (ImportError, OSError) as exc:
                raise PdfRenderError(f"WeasyPrint is not usable here: {exc}") from exc
            return data

        return await asyncio.to_thread(work)
