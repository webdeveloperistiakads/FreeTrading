"""Update Meilisearch when products change.

Phase: 3
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="search_index.update_product_index")
def update_product_index() -> None:
    raise NotImplementedError("Phase 3")
