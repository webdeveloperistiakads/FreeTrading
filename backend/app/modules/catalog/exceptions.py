"""Errors raised by catalog.

Phase: 3
"""

import uuid

from app.core.errors import AppError


class CatalogError(AppError):
    """Base error for the catalog module."""


class CategoryNotFound(CatalogError):
    def __init__(self, slug: str) -> None:
        super().__init__("category_not_found", "That category does not exist.", 404, {"slug": slug})


class ProductNotFound(CatalogError):
    def __init__(self, ref: str | uuid.UUID) -> None:
        super().__init__(
            "product_not_found", "That product does not exist.", 404, {"product": str(ref)}
        )


class InvalidStatusChange(CatalogError):
    def __init__(self, current: str, wanted: str) -> None:
        super().__init__(
            "invalid_status_change",
            f"A {current.replace('_', ' ')} product cannot become {wanted.replace('_', ' ')}.",
            409,
            {"from": current, "to": wanted},
        )


class RejectionReasonRequired(CatalogError):
    def __init__(self) -> None:
        super().__init__("rejection_reason_required", "Say why the product is rejected.", 422)


class OutOfStock(CatalogError):
    def __init__(self, available: int) -> None:
        super().__init__(
            "out_of_stock", f"Only {available} left in stock.", 409, {"available": available}
        )


class DuplicateSku(CatalogError):
    def __init__(self, sku: str) -> None:
        super().__init__("sku_taken", "This SKU is already used.", 409, {"sku": sku})


class InvalidImage(CatalogError):
    def __init__(
        self, code: str = "invalid_image", message: str = "Upload a JPEG, PNG or WebP picture."
    ) -> None:
        super().__init__(code, message, 400)


class UploadNotFound(CatalogError):
    def __init__(self) -> None:
        super().__init__(
            "upload_not_found", "We could not find that upload. Upload the file first.", 404
        )
