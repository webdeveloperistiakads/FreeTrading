# Database audit

Made by `scripts/db_audit.py` on 2026-12-01, database `freya_load_dev` (61 tables). Reads only.

The first run (2026-11-29, schema 0015) found 24 broken rules that migration 0016 fixed: 19 indexes that repeated the start of another index, 3 status columns without a CHECK (`order_status_events.from_status`, `to_status`, `shipment_events.status`) and `user_roles` without `created_at` and `updated_at` (older rows carry the time of that migration). The 3 others are accepted below.

## Rules broken (0)

None.

## Warnings (153)

**153 indexes were never used** since the statistics began. On a quiet or new database this says nothing: look again after weeks of real traffic, and never drop a unique index or one behind a foreign key for it. `addresses.ix_addresses_district_id`, `addresses.ix_addresses_division_id`, `addresses.ix_addresses_upazila_id`, `addresses.ix_addresses_user_id`, `areas.ix_areas_is_inside_dhaka`, `audit_logs.ix_audit_logs_action`, `audit_logs.ix_audit_logs_actor_user_id`, `audit_logs.ix_audit_logs_created`, `audit_logs.ix_audit_logs_entity`, `audit_logs.ix_audit_logs_request_id`, `banners.ix_banners_placement`, `cart_items.ix_cart_items_variant_id`, `categories.ix_categories_is_active`, `categories.ix_categories_parent_id`, `categories.ix_categories_sort_order`, `coupon_redemptions.ix_coupon_redemptions_coupon_id`, `coupon_redemptions.ix_coupon_redemptions_order_id`, `coupon_redemptions.ix_coupon_redemptions_user_id`, `coupons.ix_coupons_seller_id`, `deferred_tasks.ix_deferred_tasks_created`, `districts.ix_districts_is_inside_dhaka`, `districts.ix_districts_name_en`, `flash_sale_items.ix_flash_sale_items_variant_id`, `flash_sales.ix_flash_sales_ends_at`, `flash_sales.ix_flash_sales_starts_at`, `home_sections.ix_home_sections_sort_order`, `idempotency_keys.ix_idempotency_keys_created_at`, `invoices.ix_invoices_issued_at`, `notifications.ix_notifications_seller_id`, `notifications.ix_notifications_status`, `notifications.ix_notifications_user_id`, `order_items.ix_order_items_flash_sale_item_id`, `order_items.ix_order_items_prescription_id`, `order_items.ix_order_items_product_id`, `order_items.ix_order_items_seller_order_id`, `order_items.ix_order_items_variant_id`, `order_status_events.ix_order_status_events_actor_id`, `order_status_events.ix_order_status_events_created_at`, `order_status_events.ix_order_status_events_seller_order_id`, `orders.ix_orders_coupon_id`, `orders.ix_orders_number_trgm`, `orders.ix_orders_payment_status`, `orders.ix_orders_placed_at`, `orders.ix_orders_ship_phone`, `orders.ix_orders_ship_phone_trgm`, `orders.ix_orders_status`, `orders.ix_orders_unpaid_pay_by`, `orders.ix_orders_user_placed`, `pages.ix_pages_updated_by`, `payment_problems.ix_payment_problems_order_id`, `payment_problems.ix_payment_problems_payment_id`, `payment_problems.ix_payment_problems_reviewed_by`, `payment_problems.ix_payment_problems_status_created`, `payments.ix_payments_order_id`, `payments.ix_payments_status_created`, `payouts.ix_payouts_created_at`, `payouts.ix_payouts_processed_by`, `payouts.ix_payouts_seller_created`, `payouts.ix_payouts_status`, `prescription_reviews.ix_prescription_reviews_prescription_id`, `prescription_reviews.ix_prescription_reviews_reviewer_id`, `prescriptions.ix_prescriptions_expires_on`, `prescriptions.ix_prescriptions_queue`, `prescriptions.ix_prescriptions_reviewed_at`, `prescriptions.ix_prescriptions_reviewed_by`, `prescriptions.ix_prescriptions_user_created`, `product_attributes.ix_product_attributes_product_id`, `product_images.ix_product_images_product_id`, `product_images.ix_product_images_variant_id`, `product_questions.ix_product_questions_product`, `product_questions.ix_product_questions_seller_created`, `product_questions.ix_product_questions_user_id`, `product_variants.ix_product_variants_product_id`, `products.ix_products_brand_id`, `products.ix_products_category_id`, `products.ix_products_is_medicine`, `products.ix_products_min_price_poisha`, `products.ix_products_public_list`, `products.ix_products_rating_avg`, `products.ix_products_seller_id`, `products.ix_products_sold_count`, `products.ix_products_status_created`, `refunds.ix_refunds_created`, `refunds.ix_refunds_created_by`, `refunds.ix_refunds_order_id`, `refunds.ix_refunds_order_item_id`, `refunds.ix_refunds_processed_by`, `refunds.ix_refunds_return_request_id`, `refunds.ix_refunds_seller_order_id`, `refunds.ix_refunds_status`, `return_items.ix_return_items_order_item_id`, `return_items.ix_return_items_return_request_id`, `return_requests.ix_return_requests_created_at`, `return_requests.ix_return_requests_decided_by`, `return_requests.ix_return_requests_order_id`, `return_requests.ix_return_requests_seller_order_id`, `return_requests.ix_return_requests_seller_status`, `return_requests.ix_return_requests_status`, `return_requests.ix_return_requests_user_created`, `review_votes.ix_review_votes_user_id`, `reviews.ix_reviews_created`, `reviews.ix_reviews_hidden_by`, `reviews.ix_reviews_product_created`, `reviews.ix_reviews_seller_created`, `reviews.ix_reviews_user_id`, `seller_kyc.ix_seller_kyc_reviewed_by`, `seller_kyc.ix_seller_kyc_status`, `seller_ledger_entries.ix_ledger_entries_seller_available`, `seller_ledger_entries.ix_ledger_entries_seller_created`, `seller_ledger_entries.ix_seller_ledger_entries_created_by`, `seller_ledger_entries.ix_seller_ledger_entries_seller_order_id`, `seller_ledger_entries.ix_seller_ledger_entries_type`, `seller_members.ix_seller_members_seller_id`, `seller_orders.ix_seller_orders_cash_collected_at`, `seller_orders.ix_seller_orders_number_trgm`, `seller_orders.ix_seller_orders_order_id`, `seller_orders.ix_seller_orders_seller_status`, `seller_orders.ix_seller_orders_status`, `seller_payout_accounts.ix_seller_payout_accounts_seller_id`, `seller_subscriptions.ix_seller_subscriptions_ends_at`, `seller_subscriptions.ix_seller_subscriptions_plan_id`, `seller_subscriptions.ix_seller_subscriptions_seller_id`, `sellers.ix_sellers_is_active`, `sellers.ix_sellers_owner_user_id`, `sellers.ix_sellers_plan_id`, `sellers.ix_sellers_status`, `shipment_events.ix_shipment_events_occurred_at`, `shipment_events.ix_shipment_events_shipment_id`, `shipments.ix_shipments_consignment_id`, `shipments.ix_shipments_courier`, `shipments.ix_shipments_last_update_at`, `shipments.ix_shipments_status`, `shipments.ix_shipments_tracking_code`, `sms_messages.ix_sms_messages_created`, `sms_messages.ix_sms_messages_status_created`, `stock_movements.ix_stock_movements_actor_id`, `stock_movements.ix_stock_movements_reference_id`, `stock_movements.ix_stock_movements_variant_id`, `support_tickets.ix_support_tickets_assigned_to`, `support_tickets.ix_support_tickets_created`, `support_tickets.ix_support_tickets_status`, `support_tickets.ix_support_tickets_user_created`, `ticket_messages.ix_ticket_messages_author_id`, `ticket_messages.ix_ticket_messages_ticket_id`, `upazilas.ix_upazilas_is_inside_dhaka`, `upazilas.ix_upazilas_name_en`, `user_sessions.ix_user_sessions_user_id`, `users.ix_users_email_trgm`, `users.ix_users_name_trgm`, `users.ix_users_phone_trgm`, `webhooks_inbox.ix_webhooks_inbox_provider_event`, `webhooks_inbox.ix_webhooks_inbox_status`, `wishlist_items.ix_wishlist_items_product_id`

## Deliberate exceptions (11)

| Rule | Where | Detail |
| --- | --- | --- |
| primary key not UUID | `user_roles` | a link table: (user_id, role) is its natural key and the rule it must hold |
| no updated_at | `idempotency_keys` | short lived, written once and its answer filled in the same transaction |
| approximate number type | `products.rating_avg` | an average of stars shown to 2 decimals, not money; NUMERIC is exact |
| approximate number type | `sellers.rating_avg` | an average of stars shown to 2 decimals, not money; NUMERIC is exact |
| no soft delete | `product_variants` | switched off with is_active instead |
| no soft delete | `categories` | switched off with is_active instead |
| no soft delete | `sellers` | switched off with is_active instead |
| no soft delete | `coupons` | switched off with is_active instead |
| no soft delete | `seller_plans` | switched off with is_active instead |
| no soft delete | `product_images` | the shop removes a picture and its files; order lines keep their own copy of the address |
| no soft delete | `product_questions` | the application never deletes a question |

## Tables

| Table | Rows | Total size | Data | Indexes |
| --- | ---: | ---: | ---: | ---: |
| `audit_logs` | 311 | 632 kB | 96 kB | 400 kB |
| `order_status_events` | 163 | 272 kB | 24 kB | 224 kB |
| `upazilas` | 497 | 272 kB | 96 kB | 152 kB |
| `webhooks_inbox` | 46 | 264 kB | 24 kB | 168 kB |
| `shipment_events` | 46 | 256 kB | 16 kB | 168 kB |
| `products` | 159 | 248 kB | 40 kB | 176 kB |
| `sms_messages` | 4 | 224 kB | 8 kB | 168 kB |
| `orders` | 45 | 216 kB | 16 kB | 168 kB |
| `users` | 91 | 192 kB | 24 kB | 136 kB |
| `return_requests` | 5 | 160 kB | 8 kB | 144 kB |
| `seller_ledger_entries` | 73 | 160 kB | 16 kB | 112 kB |
| `seller_orders` | 53 | 160 kB | 16 kB | 112 kB |
| `pages` | 14 | 152 kB | 24 kB | 48 kB |
| `refunds` | 8 | 152 kB | 8 kB | 144 kB |
| `order_items` | 53 | 144 kB | 16 kB | 96 kB |
| `notifications` | 130 | 136 kB | 40 kB | 64 kB |
| `categories` | 70 | 128 kB | 16 kB | 80 kB |
| `reviews` | 2 | 128 kB | 8 kB | 112 kB |
| `shipments` | 17 | 128 kB | 8 kB | 112 kB |
| `product_variants` | 161 | 120 kB | 32 kB | 64 kB |
| `user_sessions` | 97 | 120 kB | 32 kB | 64 kB |
| `addresses` | 23 | 112 kB | 8 kB | 96 kB |
| `idempotency_keys` | 62 | 112 kB | 32 kB | 48 kB |
| `invoices` | 45 | 112 kB | 16 kB | 64 kB |
| `payouts` | 8 | 112 kB | 8 kB | 96 kB |
| `prescriptions` | 6 | 112 kB | 8 kB | 96 kB |
| `sellers` | 35 | 112 kB | 8 kB | 96 kB |
| `support_tickets` | 3 | 112 kB | 8 kB | 96 kB |
| `stock_movements` | 77 | 104 kB | 16 kB | 64 kB |
| `product_images` | 60 | 96 kB | 16 kB | 48 kB |
| `districts` | 64 | 88 kB | 8 kB | 80 kB |
| `seller_subscriptions` | 5 | 88 kB | 8 kB | 80 kB |
| `payments` | 45 | 80 kB | 8 kB | 64 kB |
| `product_questions` | 2 | 80 kB | 8 kB | 64 kB |
| `seller_kyc` | 16 | 80 kB | 8 kB | 64 kB |
| `seller_members` | 27 | 64 kB | 8 kB | 48 kB |
| `ticket_messages` | 8 | 64 kB | 8 kB | 48 kB |
| `areas` | 15 | 56 kB | 8 kB | 48 kB |
| `cart_items` | 5 | 56 kB | 8 kB | 48 kB |
| `coupons` | 6 | 56 kB | 8 kB | 48 kB |
| `divisions` | 8 | 56 kB | 8 kB | 48 kB |
| `flash_sale_items` | 11 | 56 kB | 8 kB | 48 kB |
| `flash_sales` | 6 | 56 kB | 8 kB | 48 kB |
| `payment_problems` | 0 | 56 kB | 0 B | 48 kB |
| `prescription_reviews` | 6 | 56 kB | 8 kB | 48 kB |
| `return_items` | 5 | 56 kB | 8 kB | 48 kB |
| `seller_payout_accounts` | 15 | 56 kB | 8 kB | 48 kB |
| `banners` | 8 | 48 kB | 8 kB | 32 kB |
| `brands` | 5 | 48 kB | 8 kB | 32 kB |
| `home_sections` | 5 | 48 kB | 8 kB | 32 kB |
| `product_attributes` | 6 | 48 kB | 8 kB | 32 kB |
| `seller_plans` | 8 | 48 kB | 8 kB | 32 kB |
| `carts` | 25 | 40 kB | 8 kB | 32 kB |
| `delivery_zones` | 2 | 40 kB | 8 kB | 32 kB |
| `webhook_event_keys` | 46 | 40 kB | 8 kB | 32 kB |
| `coupon_redemptions` | 0 | 32 kB | 0 B | 32 kB |
| `alembic_version` | 1 | 24 kB | 8 kB | 16 kB |
| `deferred_tasks` | 0 | 24 kB | 0 B | 16 kB |
| `review_votes` | 0 | 24 kB | 0 B | 24 kB |
| `user_roles` | 107 | 24 kB | 8 kB | 16 kB |
| `wishlist_items` | 0 | 24 kB | 0 B | 24 kB |
