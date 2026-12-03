"""Staff roles, permission overrides and a stricter audit log (admin phase 1).

Revision ID: 0025
Revises: 0024

- staff_members and staff_permission_overrides. Every account that holds an old staff role gets a
  staff row; user_roles stays as it is.
- At most one active owner (a unique index) and never none once there is one (checked at commit).
  The oldest active admin who is not a test account becomes the owner. With no such admin nobody
  does; `scripts.create_admin` or `scripts.create_dev_admin` names the first one later.
- audit_logs: who by name, why, area, a salted hash of the address and the device. Rows can be
  changed or removed only by the owner of the table (the monthly partition jobs), never by the
  application's role.

Downgrade drops what was added. The old roles were never changed, so every staff account can still
be told apart.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.staff_guards import (
    AUDIT_GUARD,
    AUDIT_GUARD_TRIGGER,
    KEEP_AN_OWNER,
    KEEP_AN_OWNER_TRIGGER,
    OWNER_ACCOUNT,
    OWNER_ACCOUNT_TRIGGER,
)

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

ROLES = "'owner', 'co_admin', 'operations', 'finance', 'support', 'pharmacist'"
AUDIT_COLUMNS = (
    ("actor_name", sa.String(120)),
    ("reason", sa.String(500)),
    ("ip_area", sa.String(80)),
    ("ip_hash", sa.String(64)),
    ("device", sa.String(80)),
)
# names the test and browser scripts of earlier phases gave their staff accounts
TEST_NAMES = "u.name NOT LIKE 'Test %' AND u.name NOT LIKE 'Browser %' AND u.name <> 'Money Buyer'"

MEMBERS = """
INSERT INTO staff_members
    (id, user_id, role, status, disabled_at, deleted_at, last_sign_in_at, created_at)
SELECT gen_random_uuid(), u.id,
       CASE WHEN bool_or(r.role = 'admin') THEN 'co_admin'
            WHEN bool_or(r.role = 'finance') THEN 'finance'
            WHEN bool_or(r.role = 'operations') THEN 'operations'
            WHEN bool_or(r.role = 'support') THEN 'support'
            ELSE 'pharmacist' END,
       CASE WHEN u.deleted_at IS NOT NULL THEN 'deleted'
            WHEN u.status <> 'active' THEN 'disabled'
            ELSE 'active' END,
       CASE WHEN u.status <> 'active' THEN u.updated_at END,
       u.deleted_at, u.last_login_at, u.created_at
  FROM users u JOIN user_roles r ON r.user_id = u.id
 WHERE r.role IN ('admin', 'support', 'pharmacist', 'operations', 'finance')
 GROUP BY u.id
"""

OWNER = f"""
UPDATE staff_members SET role = 'owner', updated_at = now()
 WHERE id = (SELECT m.id FROM staff_members m JOIN users u ON u.id = m.user_id
              WHERE m.role = 'co_admin' AND m.status = 'active' AND {TEST_NAMES}
              ORDER BY u.created_at, u.id LIMIT 1)
"""  # noqa: S608  (built from the constant TEST_NAMES)


def _stamps() -> list[sa.Column]:
    return [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def _id() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False)


def _user(name: str, nullable: bool = True) -> sa.Column:
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable)


def upgrade() -> None:
    op.create_table(
        "staff_members",
        _id(),
        _user("user_id", False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("status", sa.String(10), server_default="active", nullable=False),
        _user("created_by"),
        sa.Column("disabled_at", sa.DateTime(timezone=True)),
        _user("disabled_by"),
        sa.Column("disabled_reason", sa.String(500)),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("last_sign_in_at", sa.DateTime(timezone=True)),
        sa.Column("last_sign_in_device", sa.String(80)),
        sa.Column("last_sign_in_area", sa.String(80)),
        sa.Column("must_set_up_2fa", sa.Boolean(), server_default=sa.true(), nullable=False),
        *_stamps(),
        sa.PrimaryKeyConstraint("id", name="pk_staff_members"),
        sa.UniqueConstraint("user_id", name="uq_staff_members_user_id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_staff_members_user_id_users"),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_staff_members_created_by_users"
        ),
        sa.ForeignKeyConstraint(
            ["disabled_by"], ["users.id"], name="fk_staff_members_disabled_by_users"
        ),
        sa.CheckConstraint(f"role IN ({ROLES})", name="role"),
        sa.CheckConstraint("status IN ('invited', 'active', 'disabled', 'deleted')", name="status"),
    )
    op.create_index(
        "uq_staff_members_one_owner",
        "staff_members",
        [sa.text("(true)")],
        unique=True,
        postgresql_where=sa.text("role = 'owner' AND status = 'active'"),
    )
    for name, columns in (
        ("ix_staff_members_role", ["role"]),
        ("ix_staff_members_status", ["status"]),
        ("ix_staff_members_last_sign_in", ["last_sign_in_at", "id"]),
        ("ix_staff_members_created", ["created_at", "id"]),
        ("ix_staff_members_created_by", ["created_by"]),
        ("ix_staff_members_disabled_by", ["disabled_by"]),
    ):
        op.create_index(name, "staff_members", columns)
    op.create_table(
        "staff_permission_overrides",
        _id(),
        _user("staff_id", False),
        sa.Column("permission_key", sa.String(30), nullable=False),
        sa.Column("level", sa.String(10), nullable=False),
        _user("granted_by"),
        sa.Column(
            "granted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        *_stamps(),
        sa.PrimaryKeyConstraint("id", name="pk_staff_permission_overrides"),
        sa.UniqueConstraint("staff_id", "permission_key", name="uq_staff_permission_overrides_key"),
        sa.ForeignKeyConstraint(
            ["staff_id"],
            ["staff_members.id"],
            name="fk_staff_permission_overrides_staff_id_staff_members",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["granted_by"], ["users.id"], name="fk_staff_permission_overrides_granted_by_users"
        ),
        sa.CheckConstraint("level IN ('view', 'edit', 'approve', 'none')", name="level"),
    )
    op.create_index(
        "ix_staff_permission_overrides_granted_by", "staff_permission_overrides", ["granted_by"]
    )

    op.execute(MEMBERS)
    op.execute(OWNER)

    for statement in (KEEP_AN_OWNER, KEEP_AN_OWNER_TRIGGER, OWNER_ACCOUNT, OWNER_ACCOUNT_TRIGGER):
        op.execute(statement)

    for name, kind in AUDIT_COLUMNS:
        op.add_column("audit_logs", sa.Column(name, kind))
    op.execute(AUDIT_GUARD)
    op.execute(AUDIT_GUARD_TRIGGER)


def downgrade() -> None:
    op.execute("DROP TRIGGER audit_logs_append_only ON audit_logs")
    op.execute("DROP FUNCTION freya_audit_is_append_only()")
    for name, _ in reversed(AUDIT_COLUMNS):
        op.drop_column("audit_logs", name)
    op.execute("DROP TRIGGER users_owner_stays_active ON users")
    op.execute("DROP FUNCTION freya_owner_account_stays()")
    op.drop_table("staff_permission_overrides")
    op.drop_table("staff_members")
    op.execute("DROP FUNCTION freya_keep_an_owner()")
