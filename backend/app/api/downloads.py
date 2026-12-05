"""Answers that are a file to save.

Phase: seller center
"""

from fastapi import Response


def pdf_download(name: str, pdf: bytes) -> Response:
    """A PDF made for this request. It holds private facts: nothing may keep a copy."""
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "private, no-store",
        },
    )
