"""The private admin address and the office allow-list (admin phase 3).

Revision ID: 0027
Revises: 0026

New tables admin_access (one row, made by the application on first use) and
admin_allowlist_entries. Nothing that existed before is changed; downgrade drops the two.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)


def _common() -> list[sa.Column]:
    return [sa.Column("id", UUID, nullable=False)] + [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def _users(table: str, column: str) -> list[sa.schema.SchemaItem]:
    return [
        sa.Column(column, UUID, nullable=True),
        sa.ForeignKeyConstraint([column], ["users.id"], name=f"fk_{table}_{column}_users"),
    ]


def upgrade() -> None:
    op.create_table(
        "admin_access",
        *_common(),
        sa.Column("admin_path", sa.String(64), nullable=False),
        sa.Column("api_prefix", sa.String(64), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True)),
        *_users("admin_access", "changed_by"),
        sa.Column("changed_session_id", UUID),
        sa.Column("allowlist_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_admin_access"),
    )
    op.create_index("uq_admin_access_one_row", "admin_access", [sa.text("(true)")], unique=True)
    op.create_index("ix_admin_access_changed_by", "admin_access", ["changed_by"])
    table = "admin_allowlist_entries"
    op.create_table(
        table,
        *_common(),
        sa.Column("cidr", sa.String(64), nullable=False),
        sa.Column("label", sa.String(80), server_default="", nullable=False),
        *_users(table, "created_by"),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        *_users(table, "deleted_by"),
        sa.PrimaryKeyConstraint("id", name=f"pk_{table}"),
    )
    op.create_index(
        "uq_admin_allowlist_entries_live",
        table,
        ["cidr"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    for column in ("created_by", "deleted_by"):
        op.create_index(f"ix_{table}_{column}", table, [column])


def downgrade() -> None:
    op.drop_table("admin_allowlist_entries")
    op.drop_table("admin_access")
