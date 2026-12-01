# Database integrity

What the database enforces by itself, whatever the application does. Tests:
`backend/tests/test_db_integrity.py`, `backend/tests/test_db_roles.py`. Concurrency:
`backend/scripts/db_concurrency.py`.

## Guards

| Rule | Enforced by |
| --- | --- |
| Stock and reserved never below zero; never more reserved than in stock | CHECKs on `product_variants` (`reserved <= stock` new in 0018) |
| Flash sale: sold between 0 and the limit; at least 1 per person | CHECKs on `flash_sale_items` (0018) |
| A cart, order, return or refund line holds 1 to 10 pieces | CHECKs (cart older; upper limit on the others in 0018). The 10 is `app/core/limits.py` |
| Prices, discounts, fees, commission and collected cash never negative; commission rate 0 to 100% | CHECKs on the catalogue, cart, coupon, order, parcel, shop and shipment tables (0018 and older) |
| A payout or refund is more than 0; a payment is not negative | CHECKs (older) |
| One payout for a shop and run day | unique index `uq_payouts_seller_run` (a failed payout may be tried again) |
| One invoice for an order | unique index `ix_invoices_order_id` |
| One idempotency key for each user | unique `uq_idempotency_keys_user_key` |
| One ledger line for each cause | unique `seller_ledger_entries.ref` |
| One webhook for each provider event | unique `webhook_event_keys (provider, event_id)`, filled by a trigger on `webhooks_inbox` ([db-partitioning.md](db-partitioning.md)) |
| One SMS log row for one id | trigger `sms_id_once` on `sms_messages` |
| The ledger is append only | trigger `ledger_entries_are_final` refuses UPDATE and DELETE for **everyone**; the app role also has no right to UPDATE, DELETE or TRUNCATE |

Deliberately without a rule:

- `seller_ledger_entries.amount_poisha`: it is signed (a sale adds, a fee or payout takes away).
- `payments.paid_poisha`, `payment_problems.*_poisha`, `shipments.delivery_charge_poisha`: they
  record what a provider or courier said. A wrong figure must be storable so a person can see it.
- Counters such as `products.sold_count`: not money; old or imported data may not add up.
- `TRUNCATE` of the ledger by the owner role: row triggers do not see it. Only migrations use that
  role; the app role is refused.

## Removing things

The application does not erase people, shops, orders or money.

| What is "removed" | What happens |
| --- | --- |
| A person | There is no delete in the app. `users.deleted_at` (set by hand) hides the account: it cannot log in and is not listed. Orders, reviews and the ledger stay. A hard `DELETE` is refused as soon as the person has any address, cart, order, review or other history; only roles and sessions go along. Erasing personal data on request needs an anonymising job, which does not exist yet. |
| An address | Soft delete. Orders keep their own copy of the delivery address. |
| A product | Soft delete (`deleted_at`): gone from the shop, search and the seller's list. Variants, stock history, reviews and order lines stay; order lines keep name, price and picture address. A hard `DELETE` is refused while variants, order lines or reviews exist. |
| A shop | Never deleted: `status` and `is_active` switch it off and its products leave the shop. Orders, ledger and payouts stay and can still be paid. A hard `DELETE` is refused with any product, order, ledger line or payout; for a shop with none, members, documents, payout accounts and notices go along. |
| Banners, home sections, brands, reviews, payout accounts | Soft delete. |
| Categories, variants, coupons, plans | Switched off (`is_active`). |

## ON DELETE of every foreign key

92 foreign keys: 71 NO ACTION and 11 RESTRICT (both refuse the delete),
10 CASCADE.

| Removing a row of | would touch | ON DELETE | Why |
| --- | --- | --- | --- |
| `brands` | `products.brand_id` | NO ACTION | the row cannot be removed while this points at it |
| `carts` | `cart_items.cart_id` | CASCADE | a cart's lines are nothing without the cart |
| `categories` | `categories.parent_id` | NO ACTION | the row cannot be removed while this points at it |
| `categories` | `products.category_id` | NO ACTION | the row cannot be removed while this points at it |
| `coupons` | `coupon_redemptions.coupon_id` | NO ACTION | the row cannot be removed while this points at it |
| `coupons` | `orders.coupon_id` | NO ACTION | the row cannot be removed while this points at it |
| `districts` | `addresses.district_id` | NO ACTION | the row cannot be removed while this points at it |
| `districts` | `upazilas.district_id` | NO ACTION | the row cannot be removed while this points at it |
| `divisions` | `addresses.division_id` | NO ACTION | the row cannot be removed while this points at it |
| `divisions` | `districts.division_id` | NO ACTION | the row cannot be removed while this points at it |
| `flash_sale_items` | `order_items.flash_sale_item_id` | NO ACTION | the row cannot be removed while this points at it |
| `flash_sales` | `flash_sale_items.flash_sale_id` | CASCADE | refused anyway once an order line points at an item |
| `order_items` | `refunds.order_item_id` | NO ACTION | the row cannot be removed while this points at it |
| `order_items` | `return_items.order_item_id` | NO ACTION | the row cannot be removed while this points at it |
| `order_items` | `reviews.order_item_id` | NO ACTION | the row cannot be removed while this points at it |
| `orders` | `invoices.order_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `orders` | `payment_problems.order_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `orders` | `payments.order_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `orders` | `refunds.order_id` | NO ACTION | the row cannot be removed while this points at it |
| `orders` | `return_requests.order_id` | NO ACTION | the row cannot be removed while this points at it |
| `orders` | `seller_orders.order_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `payments` | `payment_problems.payment_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `prescriptions` | `prescription_reviews.prescription_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `product_variants` | `cart_items.variant_id` | NO ACTION | the row cannot be removed while this points at it |
| `product_variants` | `flash_sale_items.variant_id` | NO ACTION | the row cannot be removed while this points at it |
| `product_variants` | `order_items.variant_id` | NO ACTION | the row cannot be removed while this points at it |
| `product_variants` | `product_images.variant_id` | NO ACTION | the row cannot be removed while this points at it |
| `product_variants` | `stock_movements.variant_id` | NO ACTION | the row cannot be removed while this points at it |
| `products` | `order_items.product_id` | NO ACTION | the row cannot be removed while this points at it |
| `products` | `product_attributes.product_id` | NO ACTION | the row cannot be removed while this points at it |
| `products` | `product_images.product_id` | NO ACTION | the row cannot be removed while this points at it |
| `products` | `product_questions.product_id` | NO ACTION | the row cannot be removed while this points at it |
| `products` | `product_variants.product_id` | NO ACTION | the row cannot be removed while this points at it |
| `products` | `reviews.product_id` | NO ACTION | the row cannot be removed while this points at it |
| `products` | `wishlist_items.product_id` | NO ACTION | the row cannot be removed while this points at it |
| `return_requests` | `refunds.return_request_id` | NO ACTION | the row cannot be removed while this points at it |
| `return_requests` | `return_items.return_request_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `reviews` | `review_votes.review_id` | CASCADE | votes on a removed review |
| `seller_orders` | `order_items.seller_order_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `seller_orders` | `order_status_events.seller_order_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `seller_orders` | `refunds.seller_order_id` | NO ACTION | the row cannot be removed while this points at it |
| `seller_orders` | `return_requests.seller_order_id` | NO ACTION | the row cannot be removed while this points at it |
| `seller_orders` | `seller_ledger_entries.seller_order_id` | NO ACTION | the row cannot be removed while this points at it |
| `seller_orders` | `shipments.seller_order_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `seller_plans` | `seller_subscriptions.plan_id` | NO ACTION | the row cannot be removed while this points at it |
| `seller_plans` | `sellers.plan_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `coupons.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `notifications.seller_id` | CASCADE | messages of a shop that never traded |
| `sellers` | `payouts.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `product_questions.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `products.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `return_requests.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `reviews.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `seller_kyc.seller_id` | CASCADE | only possible for a shop with no product, order or money |
| `sellers` | `seller_ledger_entries.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `seller_members.seller_id` | CASCADE | membership of a removed shop means nothing |
| `sellers` | `seller_orders.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `sellers` | `seller_payout_accounts.seller_id` | CASCADE | only possible for a shop with no payout or money |
| `sellers` | `seller_subscriptions.seller_id` | NO ACTION | the row cannot be removed while this points at it |
| `shipments` | `shipment_events.shipment_id` | RESTRICT | money or history: kept (was CASCADE until 0018) |
| `support_tickets` | `ticket_messages.ticket_id` | CASCADE | the messages are the ticket |
| `upazilas` | `addresses.upazila_id` | NO ACTION | the row cannot be removed while this points at it |
| `upazilas` | `areas.upazila_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `addresses.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `carts.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `coupon_redemptions.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `orders.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `pages.updated_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `payment_problems.reviewed_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `payouts.processed_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `prescription_reviews.reviewer_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `prescriptions.reviewed_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `prescriptions.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `product_questions.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `refunds.created_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `refunds.processed_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `return_requests.decided_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `return_requests.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `review_votes.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `reviews.hidden_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `reviews.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `seller_kyc.reviewed_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `seller_ledger_entries.created_by` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `seller_members.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `sellers.owner_user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `stock_movements.actor_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `support_tickets.assigned_to` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `support_tickets.user_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `ticket_messages.author_id` | NO ACTION | the row cannot be removed while this points at it |
| `users` | `user_roles.user_id` | CASCADE | only possible for a person with no history at all |
| `users` | `user_sessions.user_id` | CASCADE | sessions must die with the account |
| `users` | `wishlist_items.user_id` | NO ACTION | the row cannot be removed while this points at it |

Migration `0018` changed 11 dangerous cascades to RESTRICT: deleting an order, say, would have
erased its payments, invoice and parcels with it.

## Concurrency test

`scripts/db_concurrency.py` on a throwaway database: many orders for a few popular items at once,
with payouts and refunds running beside them.

```
uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.db_concurrency
```

200 orders at once (120 for two items of 60 pieces, half adding them in the opposite order; 80 for
four items of 10), 5 payout runs at once, and 3 refunds at once for each of 30 order lines.

Last run (2026-11-29): **all checks passed** in 20 s. 100 sales (the expected number), 100 "out of
stock", 0 deadlocks, no negative or oversold stock, one payout per shop (100), 30 refunds each
charged once, ledger sums equal to the payouts and refunds. 26 "place order" and 2 "payout run"
answers were "busy" (503) and succeeded when tried again. A payout run took 3 to 16 seconds.

Two earlier runs failed and showed:

1. **Bug, fixed:** every payout run answered 500 once more than 32,767 parcels had been delivered
   in 120 days (one query argument per parcel, `ledger/repository.py`).
2. **Fixed afterwards:** the payout run held each shop's money lock until it ended. It now
   commits shop by shop (and parcel by parcel while booking late deliveries). A run that stops
   halfway keeps what it paid, writes that in the audit log and is finished by running it again; a
   shop that stays busy is retried once and then left for the next run.

`scripts/db_payout_bench.py`, two equal copies of a database with 9,337 delivered parcels not yet
in the ledger and 52 shops to pay, 30 refunds starting 3 seconds into the run:

| | Before | After |
| --- | ---: | ---: |
| Payout run | 29.6 s | 35.9 s |
| Refunds finished while the run was going | 3 of 30 | 30 of 30 |
| Slowest refund | 27.0 s | 1.2 s |
| "Busy" answers retried | 40 | 0 |
| Shops paid twice | 0 | 0 |

The run is about 20% slower because it commits about 9,400 times. Tests:
`backend/tests/test_payout_run.py`.

## Migrations forward and backward

`scripts/db_migration_times.py` passed on `freya_scale` and on an empty database, and the
model-against-database check passed on both. On the empty database (made by the owner role) all 18
went back and forward. Where an administrator created the extensions, `0001` cannot be undone; on
data with online payments `0014` refuses to go back until those rows are changed (both on purpose).
