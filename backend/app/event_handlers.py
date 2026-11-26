"""Connects every module's event handlers. Call once when the API or a Celery worker starts.

Phase: 3
"""


def register_all() -> None:
    from app.modules.auth.events import register_event_handlers as auth
    from app.modules.catalog.events import register_event_handlers as catalog
    from app.modules.content.events import register_event_handlers as content
    from app.modules.ledger.events import register_event_handlers as ledger
    from app.modules.orders.events import register_event_handlers as orders
    from app.modules.promotions.events import register_event_handlers as promotions
    from app.modules.search.events import register_event_handlers as search
    from app.modules.sellers.events import register_event_handlers as sellers
    from app.modules.shipping.events import register_event_handlers as shipping
    from app.modules.webhooks.events import register_event_handlers as webhooks

    for register in (
        auth,
        catalog,
        content,
        ledger,
        orders,
        promotions,
        search,
        sellers,
        shipping,
        webhooks,
    ):
        register()
