"""Signed upload and download links.

Phase: 3
"""


def signed_upload_url(key: str, content_type: str, expires_seconds: int = 600) -> str:
    raise NotImplementedError("Phase 3")


def signed_download_url(key: str, expires_seconds: int = 600) -> str:
    raise NotImplementedError("Phase 3")
