"""audit_logs by month, with the function that makes new months.

Revision ID: 0020
Revises: 0019

The old table stays as audit_logs_unpartitioned until checked: scripts.db_partitions old.
"""

from alembic import op

from app.core.partitions import CREATE_FUNCTION, REVOKE_FUNCTION
from migrations.partitioning import partition, unpartition

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    partition("audit_logs")
    op.execute(CREATE_FUNCTION)
    op.execute(REVOKE_FUNCTION)
    # whoever may write the log may ask for its next month
    op.execute(
        """
        DO $$
        DECLARE writer record;
        BEGIN
            FOR writer IN
                SELECT r.rolname FROM pg_class c
                CROSS JOIN LATERAL aclexplode(c.relacl) a
                JOIN pg_roles r ON r.oid = a.grantee
                WHERE c.oid = 'audit_logs'::regclass AND a.privilege_type = 'INSERT'
                  AND a.grantee <> c.relowner
            LOOP
                EXECUTE format(
                    'GRANT EXECUTE ON FUNCTION freya_create_partition(text, date) TO %I',
                    writer.rolname);
            END LOOP;
        END $$
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS freya_create_partition(text, date)")
    unpartition("audit_logs")
