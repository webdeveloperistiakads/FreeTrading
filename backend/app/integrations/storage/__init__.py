"""File storage and the storage factory.

Phase: 1
"""

from app.core.config import get_settings
from app.integrations.storage.base import Storage
from app.integrations.storage.local import LocalStorage
from app.integrations.storage.s3 import S3Storage


def get_storage() -> Storage:
    """Pick the storage backend from STORAGE_BACKEND (local or s3)."""
    if get_settings().STORAGE_BACKEND == "s3":
        return S3Storage()
    return LocalStorage()
