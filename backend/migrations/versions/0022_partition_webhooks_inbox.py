"""webhooks_inbox by month; one event once, in its own table.

Revision ID: 0022
Revises: 0021

webhook_event_keys holds (provider, event_id) and is never split or archived: a message sent
again after its month was archived is still refused. A trigger fills it.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations.partitioning import partition, unpartition

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


PAIR = "ix_webhooks_inbox_provider_event"
UNIQUE = "uq_webhooks_inbox_provider_event"
CLAIM = (
    "INSERT INTO webhook_event_keys (id, provider, event_id, created_at, updated_at) "
    "SELECT gen_random_uuid(), provider, event_id, created_at, created_at FROM webhooks_inbox "
    "ON CONFLICT (provider, event_id) DO NOTHING"
)


def upgrade() -> None:
    stamp = sa.DateTime(timezone=True)
    op.create_table(
        "webhook_event_keys",
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("event_id", sa.String(128), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", stamp, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", stamp, nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_webhook_event_keys")),
        sa.UniqueConstraint("provider", "event_id", name="uq_webhook_event_keys_provider_event"),
    )
    op.execute(CLAIM)  # the bulk of them, before anything is locked
    partition("webhooks_inbox", unique_becomes_index={PAIR: "(provider, event_id)"})
    # still in the swap's transaction: those that arrived while the table was copied
    op.execute(CLAIM)


def downgrade() -> None:
    unpartition("webhooks_inbox", index_becomes_unique={PAIR: UNIQUE})
    op.execute("DROP FUNCTION IF EXISTS freya_claim_webhook_event()")
    op.drop_table("webhook_event_keys")
