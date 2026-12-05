# Admin routes and the permission each one needs (after admin phases 1 and 2)

Taken from the running app on 3 December 2026. Paths are under `/api/v1`. Every check is on the
server; the app refuses to start while a route under `/admin` or `/pharmacy` names no permission.
Levels: view < edit < approve.

Since admin phase 3 these routes answer only through the private address (a stranger gets the 404
of any unknown address), and seven more exist under `/admin/access`, **the owner only** even if
somebody else were given the `access` permission:

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/admin/access` | access:view, owner |
| POST | `/admin/access/reveal-path` | access:approve, owner |
| POST | `/admin/access/change-path` | access:approve, owner, step-up |
| PUT | `/admin/access/allow-list` | access:approve, owner, step-up |
| POST | `/admin/access/allow-list/entries` | access:approve, owner, step-up |
| POST | `/admin/access/allow-list/entries/{entry_id}/remove` | access:approve, owner, step-up |
| PUT | `/admin/access/session-limits` | access:approve, owner, step-up |

- Routes under `/admin`: **115**, without a permission: **0**
- Staff routes under `/pharmacy`: 4
- New since the list of before: `GET /admin/audit`, `GET /admin/audit/export.csv`, `GET /admin/me`, `GET /admin/sessions`, `POST /admin/sessions/end-all`, `POST /admin/sessions/{session_id}/end`, `GET /admin/settings/sessions`, `PUT /admin/settings/sessions`, `POST /admin/step-up`, `GET /admin/team`, `POST /admin/team`, `POST /admin/team/transfer/confirm`, `POST /admin/team/transfer/start`, `GET /admin/team/{staff_id}`, `POST /admin/team/{staff_id}/delete`, `POST /admin/team/{staff_id}/disable`, `POST /admin/team/{staff_id}/enable`, `POST /admin/team/{staff_id}/resend-invite`, `POST /admin/team/{staff_id}/reset-2fa`, `POST /admin/team/{staff_id}/role`, `POST /admin/team/{staff_id}/sign-out`

## Default permissions of each role

The owner may add or remove single permissions of one person. `team` and `access` can never be held
by anybody but the owner; `settings` and `audit` can be given to a co-admin only.

| Permission | Owner | Co-admin | Operations | Finance | Support | Pharmacist |
| --- | --- | --- | --- | --- | --- | --- |
| orders | approve | approve | approve | - | view | - |
| returns | approve | approve | approve | - | - | - |
| customers | approve | approve | approve | - | view | - |
| reviews | approve | approve | approve | - | - | - |
| catalogue | approve | approve | approve | - | - | - |
| sellers | approve | approve | approve | - | - | - |
| payouts | approve | approve | - | approve | - | - |
| pharmacy | approve | approve | - | - | - | approve |
| growth | approve | approve | approve | - | - | - |
| shipping | approve | approve | approve | - | - | - |
| cod | approve | approve | - | approve | - | - |
| payments | approve | approve | approve | - | - | - |
| support | approve | approve | approve | - | approve | - |
| reports | approve | approve | view | view | - | - |
| health | approve | approve | view | - | - | - |
| sms | approve | approve | edit | - | - | - |
| team | approve | - | - | - | - | - |
| access | approve | - | - | - | - | - |
| settings | approve | - | - | - | - | - |
| audit | approve | - | - | - | - | - |

## Accounts that exist today and may do less than before

An admin who is not the owner now counts as a co-admin.

| Method | Path | Old role that loses it | Needs now |
| --- | --- | --- | --- |
| GET | `/admin/audit-logs` | admin | audit:view |
| GET | `/admin/reviews` | support | reviews:view |
| PUT | `/admin/users/{user_id}/roles` | admin | team:approve |

## Every route

| Method | Path | Permission | Roles with it by default |
| --- | --- | --- | --- |
| GET | `/admin/audit` | audit:view | Owner |
| GET | `/admin/audit-logs` | audit:view | Owner |
| GET | `/admin/audit/export.csv` | audit:view | Owner |
| GET | `/admin/banners` | growth:view | Owner, Co-admin, Operations |
| POST | `/admin/banners` | growth:edit | Owner, Co-admin, Operations |
| DELETE | `/admin/banners/{banner_id}` | growth:edit | Owner, Co-admin, Operations |
| PUT | `/admin/banners/{banner_id}` | growth:edit | Owner, Co-admin, Operations |
| GET | `/admin/brands` | catalogue:view | Owner, Co-admin, Operations |
| POST | `/admin/brands` | catalogue:edit | Owner, Co-admin, Operations |
| DELETE | `/admin/brands/{brand_id}` | catalogue:edit | Owner, Co-admin, Operations |
| PUT | `/admin/brands/{brand_id}` | catalogue:edit | Owner, Co-admin, Operations |
| GET | `/admin/categories` | catalogue:view | Owner, Co-admin, Operations |
| POST | `/admin/categories` | catalogue:edit | Owner, Co-admin, Operations |
| DELETE | `/admin/categories/{category_id}` | catalogue:edit | Owner, Co-admin, Operations |
| PUT | `/admin/categories/{category_id}` | catalogue:edit | Owner, Co-admin, Operations |
| GET | `/admin/coupons` | growth:view | Owner, Co-admin, Operations |
| POST | `/admin/coupons` | growth:edit | Owner, Co-admin, Operations |
| DELETE | `/admin/coupons/{coupon_id}` | growth:edit | Owner, Co-admin, Operations |
| PUT | `/admin/coupons/{coupon_id}` | growth:edit | Owner, Co-admin, Operations |
| GET | `/admin/flash-sales` | growth:view | Owner, Co-admin, Operations |
| POST | `/admin/flash-sales` | growth:edit | Owner, Co-admin, Operations |
| DELETE | `/admin/flash-sales/{sale_id}` | growth:edit | Owner, Co-admin, Operations |
| PUT | `/admin/flash-sales/{sale_id}` | growth:edit | Owner, Co-admin, Operations |
| GET | `/admin/home-sections` | growth:view | Owner, Co-admin, Operations |
| POST | `/admin/home-sections` | growth:edit | Owner, Co-admin, Operations |
| DELETE | `/admin/home-sections/{section_id}` | growth:edit | Owner, Co-admin, Operations |
| PUT | `/admin/home-sections/{section_id}` | growth:edit | Owner, Co-admin, Operations |
| GET | `/admin/me` | any | any active member of staff |
| GET | `/admin/orders` | orders:view | Owner, Co-admin, Operations, Support |
| GET | `/admin/orders/{number}` | orders:view | Owner, Co-admin, Operations, Support |
| POST | `/admin/orders/{number}/cancel` | orders:approve | Owner, Co-admin, Operations |
| GET | `/admin/pages` | growth:view | Owner, Co-admin, Operations |
| GET | `/admin/pages/{slug:path}` | growth:view | Owner, Co-admin, Operations |
| PUT | `/admin/pages/{slug:path}` | growth:edit | Owner, Co-admin, Operations |
| GET | `/admin/payment-problems` | payments:view | Owner, Co-admin, Operations |
| POST | `/admin/payment-problems/{problem_id}/refund` | payments:approve | Owner, Co-admin, Operations |
| POST | `/admin/payment-problems/{problem_id}/reviewed` | payments:edit | Owner, Co-admin, Operations |
| GET | `/admin/payments` | payments:view | Owner, Co-admin, Operations |
| POST | `/admin/payments/reconcile` | payments:edit | Owner, Co-admin, Operations |
| GET | `/admin/payouts` | payouts:view | Owner, Co-admin, Finance |
| POST | `/admin/payouts/run` | payouts:approve | Owner, Co-admin, Finance |
| GET | `/admin/payouts/{payout_id}` | payouts:view | Owner, Co-admin, Finance |
| POST | `/admin/payouts/{payout_id}/failed` | payouts:approve | Owner, Co-admin, Finance |
| POST | `/admin/payouts/{payout_id}/paid` | payouts:approve | Owner, Co-admin, Finance |
| POST | `/admin/payouts/{payout_id}/processing` | payouts:approve | Owner, Co-admin, Finance |
| GET | `/admin/ping` | health:view | Owner, Co-admin, Operations |
| GET | `/admin/plans` | sellers:view | Owner, Co-admin, Operations |
| POST | `/admin/plans` | payouts:approve | Owner, Co-admin, Finance |
| DELETE | `/admin/plans/{plan_id}` | payouts:approve | Owner, Co-admin, Finance |
| PUT | `/admin/plans/{plan_id}` | payouts:approve | Owner, Co-admin, Finance |
| GET | `/admin/products` | catalogue:view | Owner, Co-admin, Operations |
| GET | `/admin/products/{product_id}` | catalogue:view | Owner, Co-admin, Operations |
| POST | `/admin/products/{product_id}/approve` | catalogue:approve | Owner, Co-admin, Operations |
| POST | `/admin/products/{product_id}/archive` | catalogue:approve | Owner, Co-admin, Operations |
| POST | `/admin/products/{product_id}/reject` | catalogue:approve | Owner, Co-admin, Operations |
| GET | `/admin/refunds` | orders:view | Owner, Co-admin, Operations, Support |
| POST | `/admin/refunds` | returns:approve | Owner, Co-admin, Operations |
| GET | `/admin/refunds/{refund_id}` | orders:view | Owner, Co-admin, Operations, Support |
| POST | `/admin/refunds/{refund_id}/cancel` | returns:approve | Owner, Co-admin, Operations |
| POST | `/admin/refunds/{refund_id}/process` | returns:approve | Owner, Co-admin, Operations |
| GET | `/admin/reports/ledger.csv` | reports:view | Owner, Co-admin, Operations, Finance |
| GET | `/admin/reports/orders.csv` | reports:view | Owner, Co-admin, Operations, Finance |
| GET | `/admin/reports/summary` | reports:view | Owner, Co-admin, Operations, Finance |
| GET | `/admin/returns` | returns:view | Owner, Co-admin, Operations |
| GET | `/admin/returns/{number}` | returns:view | Owner, Co-admin, Operations |
| POST | `/admin/returns/{number}/approve` | returns:approve | Owner, Co-admin, Operations |
| POST | `/admin/returns/{number}/received` | returns:approve | Owner, Co-admin, Operations |
| POST | `/admin/returns/{number}/reject` | returns:approve | Owner, Co-admin, Operations |
| GET | `/admin/reviews` | reviews:view | Owner, Co-admin, Operations |
| POST | `/admin/reviews/{review_id}/hide` | reviews:edit | Owner, Co-admin, Operations |
| POST | `/admin/reviews/{review_id}/show` | reviews:edit | Owner, Co-admin, Operations |
| POST | `/admin/seller-orders/{number}/status` | orders:edit | Owner, Co-admin, Operations |
| GET | `/admin/sellers` | sellers:view | Owner, Co-admin, Operations |
| GET | `/admin/sellers/{seller_id}` | sellers:view | Owner, Co-admin, Operations |
| POST | `/admin/sellers/{seller_id}/adjustments` | payouts:approve | Owner, Co-admin, Finance |
| POST | `/admin/sellers/{seller_id}/approve` | sellers:approve | Owner, Co-admin, Operations |
| GET | `/admin/sellers/{seller_id}/balance` | sellers:view | Owner, Co-admin, Operations |
| PUT | `/admin/sellers/{seller_id}/commission` | payouts:approve | Owner, Co-admin, Finance |
| GET | `/admin/sellers/{seller_id}/ledger` | sellers:view | Owner, Co-admin, Operations |
| POST | `/admin/sellers/{seller_id}/payout-accounts/{account_id}/verify` | sellers:approve | Owner, Co-admin, Operations |
| POST | `/admin/sellers/{seller_id}/reactivate` | sellers:approve | Owner, Co-admin, Operations |
| POST | `/admin/sellers/{seller_id}/reject` | sellers:approve | Owner, Co-admin, Operations |
| POST | `/admin/sellers/{seller_id}/suspend` | sellers:approve | Owner, Co-admin, Operations |
| GET | `/admin/sessions` | any | any active member of staff |
| POST | `/admin/sessions/end-all` | any | any active member of staff |
| POST | `/admin/sessions/{session_id}/end` | any | any active member of staff |
| GET | `/admin/settings/sessions` | settings:view | Owner |
| PUT | `/admin/settings/sessions` | settings:approve | Owner |
| GET | `/admin/sms-messages` | sms:view | Owner, Co-admin, Operations |
| GET | `/admin/sms-messages/summary` | sms:view | Owner, Co-admin, Operations |
| POST | `/admin/step-up` | any | any active member of staff |
| GET | `/admin/team` | team:view | Owner |
| POST | `/admin/team` | team:approve | Owner |
| POST | `/admin/team/transfer/confirm` | team:approve | Owner |
| POST | `/admin/team/transfer/start` | team:approve | Owner |
| GET | `/admin/team/{staff_id}` | team:view | Owner |
| POST | `/admin/team/{staff_id}/delete` | team:approve | Owner |
| POST | `/admin/team/{staff_id}/disable` | team:approve | Owner |
| POST | `/admin/team/{staff_id}/enable` | team:approve | Owner |
| POST | `/admin/team/{staff_id}/resend-invite` | team:approve | Owner |
| POST | `/admin/team/{staff_id}/reset-2fa` | team:approve | Owner |
| POST | `/admin/team/{staff_id}/role` | team:approve | Owner |
| POST | `/admin/team/{staff_id}/sign-out` | team:approve | Owner |
| GET | `/admin/ticket-staff` | support:view | Owner, Co-admin, Operations, Support |
| GET | `/admin/tickets` | support:view | Owner, Co-admin, Operations, Support |
| GET | `/admin/tickets/{number}` | support:view | Owner, Co-admin, Operations, Support |
| POST | `/admin/tickets/{number}/assign` | support:edit | Owner, Co-admin, Operations, Support |
| POST | `/admin/tickets/{number}/reply` | support:edit | Owner, Co-admin, Operations, Support |
| POST | `/admin/tickets/{number}/status` | support:edit | Owner, Co-admin, Operations, Support |
| GET | `/admin/users` | customers:view | Owner, Co-admin, Operations, Support |
| GET | `/admin/users/{user_id}` | customers:view | Owner, Co-admin, Operations, Support |
| POST | `/admin/users/{user_id}/block` | customers:approve | Owner, Co-admin, Operations |
| POST | `/admin/users/{user_id}/reset-sessions` | customers:approve | Owner, Co-admin, Operations |
| PUT | `/admin/users/{user_id}/roles` | team:approve | Owner |
| POST | `/admin/users/{user_id}/unblock` | customers:approve | Owner, Co-admin, Operations |
| GET | `/pharmacy/prescriptions` | pharmacy:view | Owner, Co-admin, Pharmacist |
| GET | `/pharmacy/prescriptions/{prescription_id}` | pharmacy:view | Owner, Co-admin, Pharmacist |
| POST | `/pharmacy/prescriptions/{prescription_id}/approve` | pharmacy:approve | Owner, Co-admin, Pharmacist |
| POST | `/pharmacy/prescriptions/{prescription_id}/reject` | pharmacy:approve | Owner, Co-admin, Pharmacist |
