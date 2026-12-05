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


class VariantNotFound(CatalogError):
    def __init__(self, variant_id: uuid.UUID) -> None:
        super().__init__(
            "variant_not_found", "That variant does not exist.", 404, {"variant": str(variant_id)}
        )


class ImageNotFound(CatalogError):
    def __init__(self) -> None:
        super().__init__("image_not_found", "That picture does not exist.", 404)


class ImageOrderMismatch(CatalogError):
    def __init__(self) -> None:
        super().__init__(
            "image_order_mismatch",
            "The list must hold every picture of the product once. Reload the product and try again.",
            422,
        )


class LastVariant(CatalogError):
    def __init__(self) -> None:
        super().__init__("last_variant", "A product needs at least one variant on sale.", 409)


class BelowReserved(CatalogError):
    def __init__(self, reserved: int) -> None:
        super().__init__(
            "below_reserved",
            f"{reserved} are held for open orders, so the stock cannot be lower than that.",
            409,
            {"reserved": reserved},
        )


class TooMany(CatalogError):
    def __init__(self, what: str, maximum: int) -> None:
        super().__init__(
            f"too_many_{what}",
            f"A product can have at most {maximum} {what}.",
            409,
            {"maximum": maximum},
        )


class SlugTaken(CatalogError):
    def __init__(self, slug: str) -> None:
        super().__init__(
            "slug_taken", "That web address name is already used.", 409, {"slug": slug}
        )


class InvalidParent(CatalogError):
    def __init__(self) -> None:
        super().__init__("invalid_parent", "A category cannot be placed inside itself.", 409)


class CategoryInUse(CatalogError):
    def __init__(self) -> None:
        super().__init__("category_in_use", "Move its products and sub categories away first.", 409)


class BrandNotFound(CatalogError):
    def __init__(self) -> None:
        super().__init__("brand_not_found", "That brand does not exist.", 404)


class BrandInUse(CatalogError):
    def __init__(self) -> None:
        super().__init__("brand_in_use", "Products still use this brand.", 409)
