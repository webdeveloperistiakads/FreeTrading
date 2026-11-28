"""Development fallback: print the HTML with an installed Chrome or Edge (no window).

Phase: 4

For machines (Windows) without the libraries WeasyPrint needs. Not used in the Docker images.
"""

import asyncio
import os
import shutil
import subprocess  # nosec B404
import tempfile
from pathlib import Path

from app.core.config import get_settings
from app.integrations.pdf.base import PdfRenderer, PdfRenderError

TIMEOUT_SECONDS = 60

_CANDIDATES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)
_NAMES = ("chromium", "chromium-browser", "google-chrome", "microsoft-edge")


def find_browser() -> str | None:
    configured = get_settings().CHROME_PATH
    if configured:
        return configured if os.path.isfile(configured) else None
    for path in _CANDIDATES:
        if os.path.isfile(path):
            return path
    return next((found for name in _NAMES if (found := shutil.which(name))), None)


class ChromiumRenderer(PdfRenderer):
    async def render(self, html: str) -> bytes:
        browser = find_browser()
        if browser is None:
            raise PdfRenderError("No Chrome or Edge found. Set CHROME_PATH.")
        return await asyncio.to_thread(self._run, browser, html)

    def _run(self, browser: str, html: str) -> bytes:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source = Path(folder) / "invoice.html"
            target = Path(folder) / "invoice.pdf"
            source.write_text(html, encoding="utf-8")
            command = [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--disable-extensions",
                "--no-first-run",
                "--no-pdf-header-footer",
                # our own template: it needs no network at all
                "--host-resolver-rules=MAP * ~NOTFOUND",
                f"--user-data-dir={Path(folder) / 'profile'}",
                f"--print-to-pdf={target}",
                source.as_uri(),
            ]
            try:
                subprocess.run(  # noqa: S603 (fixed arguments, no shell)  # nosec B603
                    command, check=True, capture_output=True, timeout=TIMEOUT_SECONDS
                )
            except (OSError, subprocess.SubprocessError) as exc:
                raise PdfRenderError(f"The browser could not print the PDF: {exc}") from exc
            if not target.is_file():
                raise PdfRenderError("The browser did not write a PDF.")
            return target.read_bytes()
