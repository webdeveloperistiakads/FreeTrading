"""FastAPI dependencies specific to cart.

Phase: 4

  Shopper   a logged in customer. A guest gets 401 login_required (the site opens the log in
            pop-up), an expired login 401 token_expired (the site refreshes and repeats), a person
            without the customer role 403.
"""

from typing import Annotated

from fastapi import Depends, Request

from app.api.deps import DbSession, get_current_user
from app.core.permissions import Role
from app.core.security import ACCESS_COOKIE
from app.modules.auth.dependencies import AuthSvc
from app.modules.auth.exceptions import Forbidden
from app.modules.cart.exceptions import LoginRequired
from app.modules.cart.repository import CartRepository
from app.modules.cart.service import CartService
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.promotions.dependencies import build_promotions_service
from app.modules.sellers.dependencies import build_sellers_service
from app.modules.users.schemas import CurrentUser


async def get_shopper(request: Request, auth: AuthSvc) -> CurrentUser:
    if not request.cookies.get(ACCESS_COOKIE):
        raise LoginRequired
    user = await get_current_user(request, auth)
    if not user.has_role(Role.CUSTOMER):
        raise Forbidden
    return user


Shopper = Annotated[CurrentUser, Depends(get_shopper)]


def build_cart_service(session: DbSession) -> CartService:
    return CartService(
        CartRepository(session),
        build_catalog_service(session),
        build_promotions_service(session),
        build_sellers_service(session),
    )


CartSvc = Annotated[CartService, Depends(build_cart_service)]
