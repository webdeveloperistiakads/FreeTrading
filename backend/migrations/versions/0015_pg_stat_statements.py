"""The pg_stat_statements extension (which queries take the time).

Revision ID: 0015
Revises: 0014

Creating it needs a superuser on a plain server. scripts/db_roles.py creates it locally and managed
databases usually let the owner do it; where neither is true this migration warns and goes on, so
a missing statistics tool never blocks a release. The server must also load the library
(shared_preload_libraries), see docs/db-setup.md.
"""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def _tolerant(statement: str, warning: str) -> str:
    return (
        f"DO $$ BEGIN {statement}; "
        f"EXCEPTION WHEN OTHERS THEN RAISE WARNING '{warning} (%)', SQLERRM; END $$"
    )


def upgrade() -> None:
    op.execute(
        _tolerant(
            "CREATE EXTENSION IF NOT EXISTS pg_stat_statements",
            "pg_stat_statements was not created: ask the database administrator",
        )
    )


def downgrade() -> None:
    op.execute(
        _tolerant("DROP EXTENSION IF EXISTS pg_stat_statements", "pg_stat_statements was kept")
    )
