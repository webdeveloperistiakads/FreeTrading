"""Two factor sign in, server side staff sessions, invites and lockout (admin phase 2).

Revision ID: 0026
Revises: 0025

New columns on staff_members (the encrypted authenticator secret, the lockout) and new tables:
staff_invites, staff_recovery_codes, staff_sessions, staff_sign_in_attempts, staff_settings and
staff_ownership_codes. Every existing member of staff has no secret yet, so the next password sign
in only lets them set the authenticator app up.

Downgrade drops what was added; nothing that existed before is changed.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)
COLUMNS = (
    sa.Column("totp_secret_enc", sa.Text()),
    sa.Column("totp_confirmed_at", sa.DateTime(timezone=True)),
    sa.Column("totp_last_step", sa.BigInteger()),
    sa.Column("failed_attempts", sa.SmallInteger(), server_default="0", nullable=False),
    sa.Column("locked_until", sa.DateTime(timezone=True)),
    sa.Column("released_at", sa.DateTime(timezone=True)),
)
TABLES = (
    "staff_invites",
    "staff_recovery_codes",
    "staff_sessions",
    "staff_sign_in_attempts",
    "staff_settings",
    "staff_ownership_codes",
)


def _common() -> list[sa.Column]:
    return [sa.Column("id", UUID, nullable=False)] + [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def _time(name: str, nullable: bool = True) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def _table(name: str, *items: sa.schema.SchemaItem) -> None:
    op.create_table(name, *_common(), *items, sa.PrimaryKeyConstraint("id", name=f"pk_{name}"))


def _user(table: str, column: str, nullable: bool = True) -> list[sa.schema.SchemaItem]:
    return [
        sa.Column(column, UUID, nullable=nullable),
        sa.ForeignKeyConstraint([column], ["users.id"], name=f"fk_{table}_{column}_users"),
    ]


def _staff(table: str) -> list[sa.schema.SchemaItem]:
    return [
        sa.Column("staff_id", UUID, nullable=False),
        sa.ForeignKeyConstraint(
            ["staff_id"],
            ["staff_members.id"],
            name=f"fk_{table}_staff_id_staff_members",
            ondelete="CASCADE",
        ),
    ]


def upgrade() -> None:
    for column in COLUMNS:
        op.add_column("staff_members", column.copy())

    _table(
        "staff_invites",
        *_staff("staff_invites"),
        sa.Column("token_hash", sa.String(64), nullable=False),
        *_user("staff_invites", "created_by"),
        _time("expires_at", False),
        _time("used_at"),
        _time("revoked_at"),
        sa.UniqueConstraint("token_hash", name="uq_staff_invites_token_hash"),
    )
    op.create_index("ix_staff_invites_staff_id", "staff_invites", ["staff_id"])
    op.create_index("ix_staff_invites_created_by", "staff_invites", ["created_by"])

    _table(
        "staff_recovery_codes",
        *_staff("staff_recovery_codes"),
        sa.Column("code_hash", sa.String(64), nullable=False),
        _time("used_at"),
    )
    op.create_index("ix_staff_recovery_codes_staff_id", "staff_recovery_codes", ["staff_id"])

    _table(
        "staff_sessions",
        *_user("staff_sessions", "user_id", False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        _time("last_seen_at", False),
        _time("expires_at", False),
        sa.Column("idle_minutes", sa.SmallInteger(), nullable=False),
        _time("stepped_up_at"),
        sa.Column("ip_hash", sa.String(64)),
        sa.Column("ip_area", sa.String(80)),
        sa.Column("device", sa.String(80)),
        _time("revoked_at"),
        sa.Column("revoke_reason", sa.String(30)),
        sa.CheckConstraint("kind IN ('full', 'password', 'enrol')", name="ck_staff_sessions_kind"),
        sa.UniqueConstraint("token_hash", name="uq_staff_sessions_token_hash"),
    )
    op.create_index("ix_staff_sessions_user", "staff_sessions", ["user_id", "revoked_at"])

    _table(
        "staff_sign_in_attempts",
        *_user("staff_sign_in_attempts", "user_id"),
        sa.Column("step", sa.String(10), nullable=False),
        sa.Column("result", sa.String(12), nullable=False),
        sa.Column("ip_area", sa.String(80)),
        sa.Column("ip_hash", sa.String(64)),
        sa.Column("device", sa.String(80)),
    )
    op.create_index("ix_staff_sign_in_attempts_created", "staff_sign_in_attempts", ["created_at"])
    op.create_index(
        "ix_staff_sign_in_attempts_user", "staff_sign_in_attempts", ["user_id", "created_at"]
    )

    _table(
        "staff_settings",
        sa.Column("idle_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("absolute_hours", sa.SmallInteger(), nullable=False),
        *_user("staff_settings", "updated_by"),
        sa.CheckConstraint("idle_minutes BETWEEN 10 AND 120", name="ck_staff_settings_idle"),
        sa.CheckConstraint("absolute_hours BETWEEN 1 AND 24", name="ck_staff_settings_absolute"),
    )
    op.create_index("ix_staff_settings_updated_by", "staff_settings", ["updated_by"])
    op.create_index("uq_staff_settings_one_row", "staff_settings", [sa.text("(true)")], unique=True)

    _table(
        "staff_ownership_codes",
        *_staff("staff_ownership_codes"),
        sa.Column("session_id", UUID, nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        _time("expires_at", False),
        sa.Column("attempts", sa.SmallInteger(), server_default="0", nullable=False),
        _time("used_at"),
    )
    op.create_index("ix_staff_ownership_codes_staff_id", "staff_ownership_codes", ["staff_id"])


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
    for column in reversed(COLUMNS):
        op.drop_column("staff_members", column.name)
