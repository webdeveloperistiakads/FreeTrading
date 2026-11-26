"""Fake PDF renderer for tests: remembers the HTML and returns a tiny PDF-looking file.

Phase: 4
"""

from typing import ClassVar

from app.integrations.pdf.base import PdfRenderer


class FakePdfRenderer(PdfRenderer):
    # Every document "rendered" in this process, so tests can read it.
    rendered: ClassVar[list[str]] = []

    async def render(self, html: str) -> bytes:
        self.rendered.append(html)
        return b"%PDF-1.4\n% fake invoice\n%%EOF\n"
