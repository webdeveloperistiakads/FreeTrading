"""HTTP endpoints only for webhooks: read request, call service, return schema.

Phase: 5

Public addresses that couriers and payment companies call. A courier request must carry its secret
(else 401). A payment callback is only a hint: processing it asks the payment company.
fake-pay is the pretend payment company's page, for testing; it does not exist in production.
"""

import html
from typing import Annotated, Literal

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.core.money import format_tk
from app.core.rate_limit import client_ip, limit
from app.modules.payments.schemas import OnlineMethod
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


@router.post("/payments/{method}", response_model=WebhookOk, summary="A payment company's callback")
async def payment(method: OnlineMethod, request: Request, service: WebhooksSvc) -> WebhookOk:
    await limit(f"webhook:{method}:{client_ip(request)}", 600, 60)
    await service.receive_payment(
        method, dict(request.headers), dict(request.query_params), await request.body()
    )
    return WebhookOk()


FakeAction = Literal["pay", "pay_twice", "no_callback", "wrong_amount", "fail", "cancel"]
FAKE_BUTTONS: tuple[tuple[FakeAction, str], ...] = (
    ("pay", "Pay"),
    ("fail", "Fail"),
    ("cancel", "Cancel"),
    ("pay_twice", "Pay, and send the callback twice"),
    ("no_callback", "Pay, but lose the callback"),
    ("wrong_amount", "Pay Tk 1 too little"),
)


@router.get("/fake-pay/{payment_id}", response_class=HTMLResponse, include_in_schema=False)
async def fake_pay_page(payment_id: str, service: WebhooksSvc) -> HTMLResponse:
    record = await service.fake_page(payment_id)
    if record is None:
        return HTMLResponse("<h1>No such test payment</h1>", status_code=404)
    buttons = "".join(
        f'<p><button name="action" value="{value}">{label}</button></p>'
        for value, label in FAKE_BUTTONS
    )
    return HTMLResponse(
        "<!doctype html><meta charset=utf-8><meta name=robots content=noindex>"
        '<meta name=viewport content="width=device-width">'
        "<title>Test payment page</title>"
        '<body style="font-family:sans-serif;max-width:28rem;margin:3rem auto;padding:0 1rem">'
        "<h1>Test payment page</h1><p><b>No real money moves.</b></p>"
        f"<p>Order {html.escape(record['number'])}: {format_tk(record['amount'])}. "
        f"Now: {html.escape(record['state'])}.</p>"
        f'<form method="post">{buttons}</form>'
    )


@router.post("/fake-pay/{payment_id}", include_in_schema=False, response_model=None)
async def fake_pay(
    payment_id: str, action: Annotated[FakeAction, Form()], service: WebhooksSvc
) -> RedirectResponse | HTMLResponse:
    back = await service.fake_decide(payment_id, action)
    if back is None:
        return HTMLResponse("<h1>No such test payment</h1>", status_code=404)
    return RedirectResponse(back, status_code=303)
