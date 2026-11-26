"""HTTP endpoints only for webhooks: read request, call service, return schema.

Phase: 5

Public addresses that couriers call. Each request must carry its provider's secret (else 401).
"""

from fastapi import APIRouter, Request

from app.core.rate_limit import client_ip, limit
from app.modules.shipping.schemas import WebhookOk
from app.modules.webhooks.dependencies import WebhooksSvc

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


async def _receive(provider: str, request: Request, service: WebhooksSvc) -> WebhookOk:
    await limit(f"webhook:{provider}:{client_ip(request)}", 600, 60)
    await service.receive_courier(
        provider, dict(request.headers), dict(request.query_params), await request.body()
    )
    return WebhookOk()


@router.post("/pathao", response_model=WebhookOk, summary="Pathao parcel status")
async def pathao(request: Request, service: WebhooksSvc) -> WebhookOk:
    return await _receive("pathao", request, service)


@router.post("/steadfast", response_model=WebhookOk, summary="Steadfast parcel status")
async def steadfast(request: Request, service: WebhooksSvc) -> WebhookOk:
    return await _receive("steadfast", request, service)


@router.post("/redx", response_model=WebhookOk, summary="RedX parcel status")
async def redx(request: Request, service: WebhooksSvc) -> WebhookOk:
    return await _receive("redx", request, service)
