# Database

> MySQL 8 schema for the marketplace: conventions, every table, key columns, relations and indexes.
> Business meaning of statuses is in `backend.md`. API field names mirror column names where possible.

---

## 1. Conventions

| Rule | Detail |
| --- | --- |
| Engine / charset | InnoDB, `utf8mb4`, `utf8mb4_unicode_ci` (Bangla text safe) |
| Table names | `snake_case`, plural (`order_items`) |
| Primary key | `id BIGINT UNSIGNED AUTO_INCREMENT` |
| Foreign keys | `<singular>_id`, real FK constraints, `ON DELETE` rule chosen per table (default `RESTRICT`) |
| Timestamps | `created_at`, `updated_at` on every table (Laravel `timestamps()`) |
| Soft deletes | `deleted_at` only where listed (products, stores, users, categories, brands, reviews) |
| Money | `BIGINT UNSIGNED` in **poisha**, column name ends in `_amount` (or `price`, `compare_price`) |
| Percent | `INT UNSIGNED` in **basis points** (`1250` = 12.5%), name ends in `_bp` |
| Status / type | `VARCHAR(30)` holding a PHP backed-enum value; never MySQL `ENUM` |
| Booleans | `TINYINT(1)` named `is_*` / `has_*` |
| Translatable text | JSON column `{"en": "...", "bn": "..."}` (see `lang.md`) |
| Slugs | `VARCHAR(191)` unique per table; product slugs end with a 4-char hash (`-a70f`) |
| Phone | `VARCHAR(11)` normalised `01XXXXXXXXX` |
| Dates shown to users | Stored UTC, displayed `Asia/Dhaka` |
| JSON columns | Only for flexible data (translations, settings, snapshots); never for things you filter on often |

### Migration rules

- One migration per change; never edit a migration that has run in production — add a new one.
- Every new column on a big table gets a default or is nullable, so deploys don't lock tables long.
- Add an index for every foreign key and every column used in `WHERE`/`ORDER BY` on listing pages.
- Data fixes go in a separate migration or an Artisan command, never mixed with schema changes.
- Update this file in the same commit.

---

## 2. Entity overview

```
users ─┬─ addresses
       ├─ carts ── cart_items ── product_variants
       ├─ orders ── parcels ── order_items ── product_variants
       │              └─ parcel_status_histories
       ├─ returns ── return_images
       ├─ reviews ── review_images
       ├─ wishlists
       ├─ points_ledger
       └─ store_users ── stores ─┬─ products ─┬─ product_variants
                                  │            ├─ product_images
                                  │            ├─ product_attribute_values
                                  │            └─ product_questions
                                  ├─ seller_documents
                                  ├─ subscriptions ── subscription_invoices
                                  └─ payouts ── payout_items

categories (tree) ── products        brands ── products
campaigns ── campaign_products       settings, zones, commission_rules
home_sections, banners, pages, faqs, blog_posts, menus
otp_codes, notifications, activity_log, jobs, failed_jobs
```

---

## 3. Users and access

### `users`
| Column | Type | Notes |
| --- | --- | --- |
| id | bigint | PK |
| name | varchar(120) null | Asked after first OTP login |
| phone | varchar(11) unique | Primary login |
| phone_verified_at | timestamp null | |
| email | varchar(191) null unique | |
| password | varchar null | Sellers/admins only |
| preferred_locale | varchar(2) default `en` | `en` / `bn` |
| points_balance | int default 0 | Cached; source of truth is `points_ledger` |
| is_blocked | tinyint default 0 | Blocks checkout |
| two_factor_enabled | tinyint default 0 | Required for admins |
| last_login_at | timestamp null | |
| deleted_at | timestamp null | |

Roles/permissions tables come from `spatie/laravel-permission`
(`roles`, `permissions`, `model_has_roles`, `model_has_permissions`, `role_has_permissions`).

### `addresses`
`user_id` FK · `label` (Home/Office) · `recipient_name` · `phone` · `division` · `district` · `area`
(thana/upazila) · `zone_id` FK · `address_line` · `landmark` null · `postcode` null · `is_default`.
Index: `(user_id, is_default)`.

### `otp_codes`
`phone` · `code_hash` · `purpose` · `attempts` · `expires_at` · `used_at` null · `ip`.
Index: `(phone, purpose, expires_at)`. Pruned daily.

---

## 4. Sellers

### `stores`
| Column | Type | Notes |
| --- | --- | --- |
| owner_id | FK users | |
| name | varchar(120) | |
| slug | varchar unique | |
| logo_path, banner_path | varchar null | |
| about | json null | Translatable |
| tier | varchar(20) default `verified` | `official`, `verified` |
| status | varchar(30) | `draft`, `submitted`, `under_review`, `approved`, `active`, `rejected`, `suspended`, `inactive_unpaid` |
| status_reason | text null | Shown to seller on reject/suspend |
| business_type | varchar(30) | `individual`, `proprietorship`, `company` |
| business_name | varchar(191) | Legal name |
| pickup_address | json | Address + zone for courier pickup |
| contact_phone, contact_email | | |
| payout_method | varchar(20) | `bkash`, `nagad`, `bank` |
| payout_details | text (encrypted cast) | Account number, holder name — **encrypted** |
| default_courier | varchar(20) null | |
| commission_override_bp | int null | |
| rating_average | decimal(2,1) default 0 | Cached |
| rating_count, sold_count, products_count | int default 0 | Cached counters |
| performance_score | tinyint default 100 | Drops on auto-cancels, late shipping |
| is_featured | tinyint default 0 | Homepage featured stores |
| approved_at | timestamp null | |
| deleted_at | | |

Indexes: `status`, `(status, is_featured)`, `tier`.

### `store_users`
`store_id` · `user_id` · `role` (`owner`, `staff`) · `permissions` json. Unique `(store_id, user_id)`.

### `seller_documents`
`store_id` · `type` (`trade_license`, `nid_front`, `nid_back`, `tin`, `bank_proof`) · `path` (private disk)
· `status` (`pending`, `approved`, `rejected`) · `note`.

### `subscription_plans`
`name` json · `price_amount` · `billing_period` (`monthly`) · `product_limit` null · `commission_discount_bp`
· `features` json · `is_active` · `sort`.

### `subscriptions`
`store_id` · `plan_id` · `status` (`trial`, `active`, `past_due`, `cancelled`) · `current_period_start` ·
`current_period_end` · `trial_ends_at` null.

### `subscription_invoices`
`subscription_id` · `store_id` · `number` unique · `amount` · `period_start` · `period_end` · `due_at` ·
`status` (`unpaid`, `paid`, `void`) · `paid_at` · `payment_method` · `payment_reference` · `marked_by` FK users.

### `commission_rules`
`store_id` null · `category_id` null · `rate_bp` · `starts_at` null · `ends_at` null.
Resolution order in `backend.md` §4.6. Index `(store_id, category_id)`.

---

## 5. Catalogue

### `categories`
`parent_id` null FK self · `name` json · `slug` unique · `icon_path` null · `image_path` null ·
`description` json null · `seo` json null · `is_active` · `is_returnable` default 1 · `return_days` null
(overrides global) · `sort` · `depth` · `path` (materialised, e.g. `/1/14/52/`) · `deleted_at`.
Indexes: `parent_id`, `path`, `(is_active, sort)`. Max depth 3.

### `brands`
`name` · `slug` unique · `logo_path` null · `is_featured` · `is_active` · `deleted_at`.
Unique index on `LOWER(name)` (functional) to stop duplicates like "HOCO" / "hoco".

### `attributes` / `attribute_values` / `category_attribute`
- `attributes`: `code` unique (`color`, `size`, `capacity`, `wattage`), `name` json, `type`
  (`select`, `text`, `number`), `is_filterable`, `is_variant` (used to build variants).
- `attribute_values`: `attribute_id`, `value` json, `sort`.
- `category_attribute`: which attributes apply to which category, `is_required`.

### `products`
| Column | Type | Notes |
| --- | --- | --- |
| store_id | FK | |
| category_id | FK | Leaf category only |
| brand_id | FK null | |
| title | json | Translatable |
| slug | varchar unique | `title-slug-xxxx` |
| description | json | Sanitised HTML per locale |
| specifications | json | `[{name:{en,bn}, value:{en,bn}}]` |
| status | varchar(30) | `draft`, `pending_review`, `active`, `rejected`, `inactive`, `archived` |
| reject_reason | text null | |
| condition | varchar(20) default `new` | `new`, `refurbished`, `used` |
| warranty_text | json null | |
| weight_grams | int null | For delivery fee |
| min_price, max_price | bigint | Cached from variants, for sorting/filtering |
| compare_price | bigint null | Cached highest compare price |
| discount_percent | tinyint default 0 | Cached, for "20%+ off" filter |
| stock_total | int default 0 | Cached sum of variants |
| sold_count | int default 0 | |
| rating_average | decimal(2,1) default 0 | |
| rating_count | int default 0 | |
| is_featured | tinyint default 0 | |
| published_at | timestamp null | |
| seo | json null | Custom title/description |
| deleted_at | | |

Indexes: `(status, category_id)`, `(status, store_id)`, `(status, brand_id)`, `min_price`,
`sold_count`, `published_at`, `discount_percent`, FULLTEXT `(search_text)` — a generated/plain
column holding EN+BN title, brand and category names for MySQL search.

### `product_variants`
`product_id` · `sku` (unique per store) · `options` json (`{"color":"black","size":"L"}`) · `price` ·
`compare_price` null · `stock` int · `image_id` null · `is_default` · `is_active`.
Index `(product_id, is_active)`. Every product has at least one variant (the default one).

### `product_images`
`product_id` · `path_lg` · `path_md` · `path_sm` · `blur_data` text · `alt` json null · `sort`.

### `product_attribute_values`
`product_id` · `attribute_id` · `attribute_value_id` null · `value_text` null. Used for facets.
Index `(attribute_id, attribute_value_id)`.

### `product_questions`
`product_id` · `user_id` · `question` · `answer` null · `answered_by` FK users null · `answered_at` ·
`is_visible`.

---

## 6. Cart, orders, parcels

### `carts` / `cart_items`
- `carts`: `user_id` unique.
- `cart_items`: `cart_id` · `variant_id` · `qty` · `price_at_add` (to detect price changes).
  Unique `(cart_id, variant_id)`.

### `orders`
| Column | Notes |
| --- | --- |
| number | unique, `FT-YYMMDD-NNNN` |
| user_id | FK |
| status | Derived: `placed`, `processing`, `partially_delivered`, `delivered`, `cancelled`, `completed` |
| payment_method | `cod` (Phase 2: `bkash`, `nagad`, `card`) |
| payment_status | `unpaid`, `paid`, `refunded`, `partially_refunded` |
| address_snapshot | json — full address at order time |
| zone_id | FK |
| subtotal_amount, delivery_total_amount, points_discount_amount, total_amount | bigint |
| points_used | int |
| idempotency_key | varchar(64) unique — from the request header |
| customer_note | text null |
| placed_ip, user_agent | for fraud review |
| placed_at | |

Indexes: `(user_id, placed_at)`, `status`, `placed_at`.

### `parcels`
`order_id` · `store_id` · `number` unique (`FT-YYMMDD-NNNN-1`) · `status` (see `backend.md` §4.2) ·
`subtotal_amount` · `delivery_fee_amount` · `cod_amount` (what the courier collects) ·
`courier` null · `tracking_code` null · `courier_payload` json null · `delivery_attempts` ·
`confirmed_at` · `packed_at` · `shipped_at` · `delivered_at` · `completed_at` · `cancelled_at` ·
`cancel_reason` · `cancelled_by` (`customer`, `seller`, `admin`, `system`).
Indexes: `(store_id, status)`, `(status, shipped_at)`, `tracking_code`.

### `order_items`
`parcel_id` · `order_id` · `product_id` · `variant_id` · `title_snapshot` json · `variant_snapshot` json ·
`image_snapshot` · `price` · `qty` · `line_total_amount` · `commission_bp` (snapshot) ·
`commission_amount` · `commission_charged_at` null · `returned_qty` default 0.

### `parcel_status_histories`
`parcel_id` · `from_status` · `to_status` · `actor_type` · `actor_id` null · `note` · `created_at`.

### `cod_collections`
`courier` · `reference` · `amount` · `received_at` · `parcels` json (parcel ids) · `recorded_by`.

---

## 7. Returns and reviews

### `returns`
`number` unique · `order_item_id` · `parcel_id` · `user_id` · `store_id` · `qty` · `reason`
(`damaged`, `wrong_item`, `not_as_described`, `defective`, `other`) · `description` · `status`
(see `backend.md` §4.4) · `refund_method` (`points`, `bkash`, `bank`) · `refund_amount` ·
`refund_reference` null · `decided_by` · `decided_at` · `seller_note` · `admin_note`.
Indexes: `(store_id, status)`, `(user_id, created_at)`.

### `return_images`
`return_id` · `path` · `sort`.

### `reviews`
`order_item_id` unique (one review per purchased item) · `product_id` · `store_id` · `user_id` ·
`rating` tinyint 1–5 · `text` null · `seller_reply` null · `replied_at` · `is_visible` default 1 ·
`helpful_count` · `deleted_at`. Index `(product_id, is_visible, created_at)`.

### `review_images`
`review_id` · `path` · `sort`.

### `wishlists`
`user_id` · `product_id`. Unique `(user_id, product_id)`.

---

## 8. Money out: payouts and points

### `payouts`
`store_id` · `number` unique · `period_start` · `period_end` · `gross_amount` · `commission_amount` ·
`fees_amount` · `adjustments_amount` (signed: `BIGINT`, not unsigned) · `net_amount` · `status`
(`pending`, `approved`, `on_hold`, `paid`) · `method` · `reference` null · `paid_at` · `approved_by`.
Unique `(store_id, period_start)` — makes the weekly job idempotent.

### `payout_items`
`payout_id` · `type` (`sale`, `commission`, `return_reversal`, `subscription`, `adjustment`) ·
`order_item_id` null · `return_id` null · `amount` (signed) · `description`.

### `points_ledger`
`user_id` · `delta` (signed int) · `reason` (`earn`, `redeem`, `refund`, `expire`, `admin_adjust`) ·
`order_id` null · `return_id` null · `expires_at` null · `note` · `created_by` null.
Index `(user_id, created_at)`.

---

## 9. Campaigns and CMS

### `campaigns`
`name` json · `slug` unique · `type` (`flash_sale`, `seasonal`) · `banner_path` · `starts_at` · `ends_at` ·
`is_active`. Index `(is_active, starts_at, ends_at)`.

### `campaign_products`
`campaign_id` · `variant_id` · `campaign_price` · `stock_cap` · `sold` default 0 · `sort`.
Unique `(campaign_id, variant_id)`. A variant can be in only one **running** campaign at a time
(checked in the Action, not by a DB constraint).

### `home_sections`
`type` (`hero`, `banner_row`, `flash_sale`, `product_rail`, `tabbed_rail`, `store_rail`, `brand_rail`,
`trust_strip`, `faq`, `html`; `html` with `config.block` = `category_shortcuts`, `seller_cta` or `seo_text`
renders a built-in homepage block, so those blocks stay reorderable without new types) · `title` json · `subtitle` json · `config` json (source, ids, tabs, limit) ·
`sort` · `is_active` · `starts_at` null · `ends_at` null.

### Other content tables
- `banners`: `placement` · `image_path` (desktop) · `image_mobile_path` · `link` · `alt` json · `sort` ·
  `starts_at` · `ends_at` · `is_active`.
- `pages`: `slug` unique · `title` json · `content` json · `seo` json · `is_published`.
- `faqs`: `question` json · `answer` json · `group` · `sort`.
- `blog_posts`: `slug` unique · `title` json · `excerpt` json · `content` json · `cover_path` ·
  `author_id` · `published_at` · `seo` json.
- `menus`: `location` (`header`, `footer_1`…) · `items` json.

---

## 10. Settings and system

### `zones`
`code` unique (`dhaka_inside`, `dhaka_suburb`, `outside_dhaka`) · `name` json · `fee_amount` ·
`extra_per_kg_amount` · `eta_text` json · `districts` json · `sort` · `is_active`.

### `settings`
`group` · `key` unique · `value` json · `updated_by`.

### `notification_templates`
`event` · `channel` (`sms`, `email`) · `subject` json null · `body` json · `is_active`.

### System tables (Laravel / packages)
`jobs`, `job_batches`, `failed_jobs`, `cache` (if DB cache), `sessions`, `personal_access_tokens`,
`notifications`, `activity_log`, `password_reset_tokens`.

---

## 11. Seeders

| Seeder | Runs in | Creates |
| --- | --- | --- |
| `RolesAndPermissionsSeeder` | All environments | Roles + permissions from `backend.md` §5 |
| `SuperAdminSeeder` | All (reads phone/email from `.env`) | First admin |
| `ZonesSeeder` | All | 3 default zones |
| `SettingsSeeder` | All | Default settings |
| `SubscriptionPlansSeeder` | All | Starter plans (prices TBD) |
| `CategorySeeder` | All | Initial category tree |
| `MarketplaceDemoSeeder` | **Local/staging only** | Sellers, products, orders for testing |

---

## 12. Backups and data retention

- Daily full `mysqldump` (see `server.md`), kept 14 days; weekly kept 8 weeks; one copy off-server.
- `otp_codes`: delete after 24 h. `activity_log`: keep 1 year. Laravel logs: 14 days.
- Account deletion: anonymise `users` (name, phone, email cleared) but keep orders for accounting.