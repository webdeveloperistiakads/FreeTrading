"""Approve or reject a shop or a product, until the admin screens arrive (Phase 6).

    uv run python -m scripts.review shop <slug> active|rejected|suspended [--reason "..."]
    uv run python -m scripts.review product <slug> active|rejected [--reason "..."]

Run it only on your own machine or on the server by the owner: whoever can run it is an admin.

Phase: 5
"""

import argparse
import asyncio

from app.core import events
from app.db_models import load_all_models
from app.event_handlers import register_all
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.sellers.dependencies import build_seller_accounts
from app.workers.db import task_session


async def run(kind: str, slug: str, decision: str, reason: str | None) -> str:
    load_all_models()
    register_all()
    pending = events.start_collecting()
    async with task_session() as session:
        if kind == "shop":
            await build_seller_accounts(session).review(slug, decision, reason=reason)
        else:
            catalog = build_catalog_service(session)
            product_id = await catalog.product_id_for_slug(slug)
            if product_id is None:
                raise SystemExit(f"No product with the slug {slug}")
            await catalog.set_status(product_id, decision, reason)
    await events.flush(pending)  # after the commit: texts, search and caches
    return f"{kind} {slug} is now {decision}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Approve or reject a shop or a product.")
    parser.add_argument("kind", choices=["shop", "product"])
    parser.add_argument("slug")
    parser.add_argument("decision", choices=["active", "rejected", "suspended"])
    parser.add_argument("--reason")
    args = parser.parse_args()
    print(asyncio.run(run(args.kind, args.slug, args.decision, args.reason)))


if __name__ == "__main__":
    main()
