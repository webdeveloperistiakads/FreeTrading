"""Meilisearch client and index settings.

Phase: 3
"""


class MeiliClient:
    async def index_documents(self, index: str, documents: list[dict[str, object]]) -> None:
        raise NotImplementedError("Phase 3")

    async def search(self, index: str, query: str) -> dict[str, object]:
        raise NotImplementedError("Phase 3")
