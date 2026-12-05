"""Integrity guards in the database itself (docs/db-integrity.md).

Revision ID: 0018
Revises: 0017

- CHECK constraints: stock and flash sale counts stay within their limits, quantities stay between
  1 and the most one line may hold (10), money that cannot be negative is not.
- Foreign keys of money and order history change from ON DELETE CASCADE to RESTRICT: removing an
  order, a payment, a parcel, a return or a prescription can no longer silently take its records
  along. The application never deletes any of them.

Everything is added NOT VALID (a short lock) and then validated without blocking writes. If a row
breaks a rule, validation fails and names the constraint; fix the row and run it again.
"""

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

CHECKS = (
    # table, name, condition (a NULL value passes a CHECK)
    ("product_variants", "reserved_within_stock", "reserved <= stock"),
    ("product_variants", "price_not_negative", "price_poisha >= 0"),
    ("product_variants", "compare_price_not_negative", "compare_at_price_poisha >= 0"),
    ("product_variants", "weight_not_negative", "weight_grams >= 0"),
    ("products", "prices_not_negative", "min_price_poisha >= 0 AND compare_at_price_poisha >= 0"),
    ("cart_items", "price_not_negative", "price_at_add_poisha >= 0"),
    (
        "coupons",
        "amounts_not_negative",
        "value > 0 AND min_order_poisha >= 0 AND max_discount_poisha > 0",
    ),
    ("coupon_redemptions", "discount_not_negative", "discount_poisha >= 0"),
    ("flash_sale_items", "sale_price_not_negative", "sale_price_poisha >= 0"),
    ("flash_sale_items", "sold_within_limit", "sold >= 0 AND sold <= stock_limit"),
    ("flash_sale_items", "per_user_limit_positive", "per_user_limit >= 1"),
    ("order_items", "qty_max", "qty <= 10"),
    (
        "order_items",
        "amounts_not_negative",
        "unit_price_poisha >= 0 AND list_price_poisha >= 0 AND line_total_poisha >= 0",
    ),
    ("return_items", "qty_max", "qty <= 10"),
    ("refunds", "qty_max", "qty <= 10"),
    (
        "orders",
        "amounts_not_negative",
        "subtotal_poisha >= 0 AND delivery_fee_poisha >= 0 AND discount_poisha >= 0",
    ),
    (
        "seller_orders",
        "amounts_not_negative",
        "subtotal_poisha >= 0 AND delivery_fee_poisha >= 0 AND discount_poisha >= 0 "
        "AND commission_poisha >= 0 AND cash_collected_poisha >= 0",
    ),
    ("seller_orders", "commission_rate", "commission_bps >= 0 AND commission_bps <= 10000"),
    ("sellers", "commission_rate", "commission_bps >= 0 AND commission_bps <= 10000"),
    ("shipments", "cod_not_negative", "cod_amount_poisha >= 0"),
)
# table, column, the table it points at: CASCADE before, RESTRICT from now on
KEPT_RECORDS = (
    ("seller_orders", "order_id", "orders"),
    ("payments", "order_id", "orders"),
    ("invoices", "order_id", "orders"),
    ("payment_problems", "order_id", "orders"),
    ("payment_problems", "payment_id", "payments"),
    ("order_items", "seller_order_id", "seller_orders"),
    ("order_status_events", "seller_order_id", "seller_orders"),
    ("shipments", "seller_order_id", "seller_orders"),
    ("shipment_events", "shipment_id", "shipments"),
    ("return_items", "return_request_id", "return_requests"),
    ("prescription_reviews", "prescription_id", "prescriptions"),
)


def _foreign_keys(on_delete: str) -> list[tuple[str, str]]:
    made = []
    for table, column, target in KEPT_RECORDS:
        name = f"fk_{table}_{column}_{target}"
        op.execute(
            f"ALTER TABLE {table} DROP CONSTRAINT {name}, ADD CONSTRAINT {name} "
            f"FOREIGN KEY ({column}) REFERENCES {target} (id) ON DELETE {on_delete} NOT VALID"
        )
        made.append((table, name))
    return made


def _validate(made: list[tuple[str, str]]) -> None:
    with op.get_context().autocommit_block():
        for table, name in made:
            op.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT {name}")


def upgrade() -> None:
    made = _foreign_keys("RESTRICT")
    for table, name, condition in CHECKS:
        full = f"ck_{table}_{name}"
        op.execute(
            f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {full}, "
            f"ADD CONSTRAINT {full} CHECK ({condition}) NOT VALID"
        )
        made.append((table, full))
    _validate(made)


def downgrade() -> None:
    for table, name, _ in CHECKS:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS ck_{table}_{name}")
    _validate(_foreign_keys("CASCADE"))
