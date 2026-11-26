"""Errors raised by invoices.

Phase: 4
"""

from app.core.errors import AppError


class InvoicesError(AppError):
    """Base error for the invoices module."""


class InvoiceNotFound(InvoicesError):
    def __init__(self) -> None:
        super().__init__("invoice_not_found", "That invoice does not exist.", 404)


class InvoiceUnavailable(InvoicesError):
    def __init__(self) -> None:
        super().__init__(
            "invoice_unavailable",
            "We could not make the invoice just now. Please try again in a moment.",
            503,
        )
