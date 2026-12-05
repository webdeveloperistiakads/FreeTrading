"""Collects every module router under /api/v1.

Phase: 1
"""

from fastapi import APIRouter

from app.modules.admin.access_router import router as access_router
from app.modules.admin.router import router as admin_router
from app.modules.admin.staff_router import router as staff_router
from app.modules.admin.team_router import router as team_router
from app.modules.auth.router import router as auth_router
from app.modules.cart.router import router as cart_router
from app.modules.catalog.admin_router import router as admin_catalog_router
from app.modules.catalog.router import router as catalog_router
from app.modules.catalog.router import uploads_router
from app.modules.catalog.seller_router import router as seller_catalog_router
from app.modules.checkout.router import router as checkout_router
from app.modules.content.admin_router import router as admin_content_router
from app.modules.content.router import router as content_router
from app.modules.engagement.admin_router import router as admin_reviews_router
from app.modules.engagement.router import router as engagement_router
from app.modules.engagement.router import seller_router as seller_engagement_router
from app.modules.invoices.router import router as invoices_router
from app.modules.ledger.admin_router import router as admin_ledger_router
from app.modules.ledger.router import router as ledger_router
from app.modules.ledger.seller_router import router as seller_ledger_router
from app.modules.locations.router import router as locations_router
from app.modules.notifications.admin_router import router as admin_notifications_router
from app.modules.notifications.router import router as notifications_router
from app.modules.orders.admin_router import router as admin_orders_router
from app.modules.orders.router import router as orders_router
from app.modules.orders.router import track_router
from app.modules.orders.seller_router import router as seller_orders_router
from app.modules.payments.admin_router import router as admin_payments_router
from app.modules.payments.router import router as payments_router
from app.modules.pharmacy.router import router as prescriptions_router
from app.modules.pharmacy.router import staff_router as pharmacy_router
from app.modules.promotions.admin_router import router as admin_promotions_router
from app.modules.promotions.router import router as promotions_router
from app.modules.returns.admin_router import router as admin_returns_router
from app.modules.returns.router import router as returns_router
from app.modules.returns.router import seller_router as seller_returns_router
from app.modules.search.router import router as search_router
from app.modules.sellers.admin_router import router as admin_sellers_router
from app.modules.sellers.router import plans_router, seller_router
from app.modules.sellers.router import router as sellers_router
from app.modules.shipping.router import router as shipping_router
from app.modules.shipping.router import seller_router as seller_shipping_router
from app.modules.support.admin_router import router as admin_support_router
from app.modules.support.router import router as support_router
from app.modules.users.admin_router import router as admin_users_router
from app.modules.users.router import router as users_router
from app.modules.webhooks.router import router as webhooks_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(users_router, prefix="/me", tags=["me"])
api_router.include_router(catalog_router, tags=["catalog"])
api_router.include_router(uploads_router, prefix="/uploads", tags=["uploads"])
api_router.include_router(search_router, prefix="/search", tags=["search"])
api_router.include_router(promotions_router, prefix="/promotions", tags=["promotions"])
api_router.include_router(cart_router, prefix="/cart", tags=["cart"])
api_router.include_router(checkout_router, prefix="/checkout", tags=["checkout"])
api_router.include_router(orders_router, prefix="/orders", tags=["orders"])
api_router.include_router(track_router, prefix="/track", tags=["tracking"])
api_router.include_router(shipping_router, prefix="/shipping", tags=["shipping"])
api_router.include_router(payments_router, prefix="/payments", tags=["payments"])
api_router.include_router(returns_router, prefix="/returns", tags=["returns"])
api_router.include_router(sellers_router, prefix="/sellers", tags=["sellers"])
api_router.include_router(seller_router, prefix="/seller", tags=["seller center"])
api_router.include_router(seller_catalog_router, prefix="/seller", tags=["seller center"])
api_router.include_router(seller_orders_router, prefix="/seller", tags=["seller center"])
api_router.include_router(seller_shipping_router, prefix="/seller", tags=["seller center"])
api_router.include_router(seller_ledger_router, prefix="/seller", tags=["seller center"])
api_router.include_router(plans_router, prefix="/seller-plans", tags=["sellers"])
api_router.include_router(ledger_router, prefix="/ledger", tags=["ledger"])
api_router.include_router(pharmacy_router, prefix="/pharmacy", tags=["pharmacy"])
api_router.include_router(engagement_router, tags=["engagement"])
api_router.include_router(prescriptions_router, prefix="/prescriptions", tags=["prescriptions"])
api_router.include_router(seller_engagement_router, prefix="/seller", tags=["seller center"])
api_router.include_router(seller_returns_router, prefix="/seller/returns", tags=["seller center"])
api_router.include_router(admin_reviews_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_support_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_notifications_router, prefix="/admin", tags=["admin"])
api_router.include_router(support_router, prefix="/support", tags=["support"])
api_router.include_router(content_router, tags=["content"])
api_router.include_router(invoices_router, prefix="/invoices", tags=["invoices"])
api_router.include_router(notifications_router, prefix="/notifications", tags=["notifications"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(team_router, prefix="/admin", tags=["admin"])
api_router.include_router(access_router, prefix="/admin", tags=["admin"])
api_router.include_router(staff_router, prefix="/staff", tags=["staff sign in"])
api_router.include_router(admin_sellers_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_ledger_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_returns_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_catalog_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_promotions_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_content_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_users_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_orders_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_payments_router, prefix="/admin", tags=["admin"])
api_router.include_router(webhooks_router, prefix="/webhooks", tags=["webhooks"])

api_router.include_router(locations_router, prefix="/locations", tags=["locations"])
