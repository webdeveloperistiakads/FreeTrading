# Admin routes and who may call them, before the permission model

Taken from the running route table on 3 December 2026, before Admin phase 1. All paths are under
`/api/v1`. "A, B" means either role is enough. Every check is on the server.

- Routes under `/admin`: **94**, without any role check: **0**
- admin: 81, admin, support: 13
- Staff routes outside `/admin`: 6
- There is no `finance`, `operations`, `owner` or `co_admin` role yet.

## Under /admin

| Method | Path | Role that may call it |
| --- | --- | --- |
| GET | `/admin/audit-logs` | admin |
| GET | `/admin/banners` | admin |
| POST | `/admin/banners` | admin |
| DELETE | `/admin/banners/{banner_id}` | admin |
| PUT | `/admin/banners/{banner_id}` | admin |
| GET | `/admin/brands` | admin |
| POST | `/admin/brands` | admin |
| DELETE | `/admin/brands/{brand_id}` | admin |
| PUT | `/admin/brands/{brand_id}` | admin |
| GET | `/admin/categories` | admin |
| POST | `/admin/categories` | admin |
| DELETE | `/admin/categories/{category_id}` | admin |
| PUT | `/admin/categories/{category_id}` | admin |
| GET | `/admin/coupons` | admin |
| POST | `/admin/coupons` | admin |
| DELETE | `/admin/coupons/{coupon_id}` | admin |
| PUT | `/admin/coupons/{coupon_id}` | admin |
| GET | `/admin/flash-sales` | admin |
| POST | `/admin/flash-sales` | admin |
| DELETE | `/admin/flash-sales/{sale_id}` | admin |
| PUT | `/admin/flash-sales/{sale_id}` | admin |
| GET | `/admin/home-sections` | admin |
| POST | `/admin/home-sections` | admin |
| DELETE | `/admin/home-sections/{section_id}` | admin |
| PUT | `/admin/home-sections/{section_id}` | admin |
| GET | `/admin/orders` | admin, support |
| GET | `/admin/orders/{number}` | admin, support |
| POST | `/admin/orders/{number}/cancel` | admin |
| GET | `/admin/pages` | admin |
| GET | `/admin/pages/{slug:path}` | admin |
| PUT | `/admin/pages/{slug:path}` | admin |
| GET | `/admin/payment-problems` | admin |
| POST | `/admin/payment-problems/{problem_id}/refund` | admin |
| POST | `/admin/payment-problems/{problem_id}/reviewed` | admin |
| GET | `/admin/payments` | admin |
| POST | `/admin/payments/reconcile` | admin |
| GET | `/admin/payouts` | admin |
| POST | `/admin/payouts/run` | admin |
| GET | `/admin/payouts/{payout_id}` | admin |
| POST | `/admin/payouts/{payout_id}/failed` | admin |
| POST | `/admin/payouts/{payout_id}/paid` | admin |
| POST | `/admin/payouts/{payout_id}/processing` | admin |
| GET | `/admin/ping` | admin |
| GET | `/admin/plans` | admin |
| POST | `/admin/plans` | admin |
| DELETE | `/admin/plans/{plan_id}` | admin |
| PUT | `/admin/plans/{plan_id}` | admin |
| GET | `/admin/products` | admin |
| GET | `/admin/products/{product_id}` | admin |
| POST | `/admin/products/{product_id}/approve` | admin |
| POST | `/admin/products/{product_id}/archive` | admin |
| POST | `/admin/products/{product_id}/reject` | admin |
| GET | `/admin/refunds` | admin, support |
| POST | `/admin/refunds` | admin |
| GET | `/admin/refunds/{refund_id}` | admin, support |
| POST | `/admin/refunds/{refund_id}/cancel` | admin |
| POST | `/admin/refunds/{refund_id}/process` | admin |
| GET | `/admin/reports/ledger.csv` | admin |
| GET | `/admin/reports/orders.csv` | admin |
| GET | `/admin/reports/summary` | admin |
| GET | `/admin/returns` | admin |
| GET | `/admin/returns/{number}` | admin |
| POST | `/admin/returns/{number}/approve` | admin |
| POST | `/admin/returns/{number}/received` | admin |
| POST | `/admin/returns/{number}/reject` | admin |
| GET | `/admin/reviews` | admin, support |
| POST | `/admin/reviews/{review_id}/hide` | admin |
| POST | `/admin/reviews/{review_id}/show` | admin |
| POST | `/admin/seller-orders/{number}/status` | admin |
| GET | `/admin/sellers` | admin |
| GET | `/admin/sellers/{seller_id}` | admin |
| POST | `/admin/sellers/{seller_id}/adjustments` | admin |
| POST | `/admin/sellers/{seller_id}/approve` | admin |
| GET | `/admin/sellers/{seller_id}/balance` | admin |
| PUT | `/admin/sellers/{seller_id}/commission` | admin |
| GET | `/admin/sellers/{seller_id}/ledger` | admin |
| POST | `/admin/sellers/{seller_id}/payout-accounts/{account_id}/verify` | admin |
| POST | `/admin/sellers/{seller_id}/reactivate` | admin |
| POST | `/admin/sellers/{seller_id}/reject` | admin |
| POST | `/admin/sellers/{seller_id}/suspend` | admin |
| GET | `/admin/sms-messages` | admin |
| GET | `/admin/sms-messages/summary` | admin |
| GET | `/admin/ticket-staff` | admin, support |
| GET | `/admin/tickets` | admin, support |
| GET | `/admin/tickets/{number}` | admin, support |
| POST | `/admin/tickets/{number}/assign` | admin, support |
| POST | `/admin/tickets/{number}/reply` | admin, support |
| POST | `/admin/tickets/{number}/status` | admin, support |
| GET | `/admin/users` | admin, support |
| GET | `/admin/users/{user_id}` | admin, support |
| POST | `/admin/users/{user_id}/block` | admin |
| POST | `/admin/users/{user_id}/reset-sessions` | admin |
| PUT | `/admin/users/{user_id}/roles` | admin |
| POST | `/admin/users/{user_id}/unblock` | admin |

## Staff routes outside /admin

| Method | Path | Role that may call it |
| --- | --- | --- |
| GET | `/pharmacy/prescriptions` | admin, pharmacist |
| GET | `/pharmacy/prescriptions/{prescription_id}` | admin, pharmacist |
| POST | `/pharmacy/prescriptions/{prescription_id}/approve` | admin, pharmacist |
| POST | `/pharmacy/prescriptions/{prescription_id}/reject` | admin, pharmacist |
| POST | `/uploads/confirm` | admin, seller_owner, seller_staff |
| POST | `/uploads/image-url` | admin, seller_owner, seller_staff |
