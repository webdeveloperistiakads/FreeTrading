"""Build invoice PDFs.

Phase: 4
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="invoices.build_invoice_pdf")
def build_invoice_pdf() -> None:
    raise NotImplementedError("Phase 4")
