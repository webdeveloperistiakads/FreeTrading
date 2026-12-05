"""HTTP endpoints only for cart: read request, call service, return schema.

Phase: 4

Who can call: a logged in customer (see dependencies.get_shopper). Every answer is the whole cart.
"""

import uuid

from fastapi import APIRouter

from app.modules.cart.dependencies import CartSvc, Shopper
from app.modules.cart.schemas import AddItemIn, CartOut, UpdateItemIn

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


@router.get("", response_model=CartOut, summary="My cart, grouped by shop, with live prices")
async def get_cart(user: Shopper, service: CartSvc) -> CartOut:
    return await service.view(user.id)


@router.post("/items", response_model=CartOut, summary="Add a variant (or add to its quantity)")
async def add_item(body: AddItemIn, user: Shopper, service: CartSvc) -> CartOut:
    return await service.add_item(user.id, body.variant_id, body.qty)


@router.patch("/items/{item_id}", response_model=CartOut, summary="Set the quantity of a line")
async def update_item(
    item_id: uuid.UUID, body: UpdateItemIn, user: Shopper, service: CartSvc
) -> CartOut:
    return await service.set_quantity(user.id, item_id, body.qty)


@router.delete("/items/{item_id}", response_model=CartOut, summary="Remove a line")
async def remove_item(item_id: uuid.UUID, user: Shopper, service: CartSvc) -> CartOut:
    return await service.remove_item(user.id, item_id)


@router.delete("", response_model=CartOut, summary="Empty the cart")
async def clear_cart(user: Shopper, service: CartSvc) -> CartOut:
    return await service.clear(user.id)
