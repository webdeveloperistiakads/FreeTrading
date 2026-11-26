"""HTTP endpoints only for search: read request, call service, return schema.

Phase: 3

Public. 30 requests per 10 seconds per IP (the website's own server is not counted).
"""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.core.rate_limit import client_ip, is_site_server, limit
from app.integrations.search.base import SearchQuery
from app.modules.search.dependencies import SearchSvc
from app.modules.search.schemas import SearchPage, SearchSort, SuggestOut

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


async def _limit_visitors(request: Request) -> None:
    if not is_site_server(request):
        await limit(f"search:{client_ip(request)}", 30, 10)


@router.get("", response_model=SearchPage, summary="Search products (typos allowed)")
async def search(
    request: Request,
    service: SearchSvc,
    q: Annotated[str, Query(max_length=100)] = "",
    category: str | None = None,
    brand: str | None = None,
    min_price: Annotated[int | None, Query(ge=0, description="Poisha")] = None,
    max_price: Annotated[int | None, Query(ge=0, description="Poisha")] = None,
    rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    in_stock: bool | None = None,
    is_medicine: bool | None = None,
    seller: Annotated[str | None, Query(description="Seller slug")] = None,
    return_days: Annotated[int | None, Query(ge=1, le=30)] = None,
    sort: SearchSort = "relevance",
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    limit_: Annotated[int, Query(alias="limit", ge=1, le=100)] = 20,
) -> SearchPage:
    await _limit_visitors(request)
    return await service.search(
        SearchQuery(
            q=q.strip(),
            category=category,
            brand=brand,
            min_price_poisha=min_price,
            max_price_poisha=max_price,
            rating=rating,
            in_stock=in_stock,
            is_medicine=is_medicine,
            seller=seller,
            return_days=return_days,
            sort=sort,
            page=page,
            limit=limit_,
        )
    )


@router.get(
    "/suggest", response_model=SuggestOut, summary="Search-as-you-type: up to 8 suggestions"
)
async def suggest(
    request: Request, service: SearchSvc, q: Annotated[str, Query(max_length=100)] = ""
) -> SuggestOut:
    await _limit_visitors(request)
    return await service.suggest(q)
