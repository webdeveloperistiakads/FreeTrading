"""Database guards of admin phase 1: there is always an owner once there is one, and audit rows
are never rewritten by the application.

Phase: admin 1

Run by migration 0025 and, for databases built from the models (the tests), by
app/modules/admin/models.py. Changing this SQL needs a new migration.
"""

KEEP_AN_OWNER = """
CREATE OR REPLACE FUNCTION freya_keep_an_owner() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.role = 'owner' AND OLD.status = 'active'
       AND NOT EXISTS (SELECT 1 FROM staff_members WHERE role = 'owner' AND status = 'active') THEN
        RAISE check_violation USING MESSAGE = 'the last active owner cannot be removed',
            CONSTRAINT = 'staff_members_keep_an_owner';
    END IF;
    RETURN NULL;
END $$
"""

OWNER_ACCOUNT = """
CREATE OR REPLACE FUNCTION freya_owner_account_stays() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (NEW.status <> 'active' OR NEW.deleted_at IS NOT NULL)
       AND EXISTS (SELECT 1 FROM staff_members
                    WHERE user_id = NEW.id AND role = 'owner' AND status = 'active') THEN
        RAISE check_violation USING MESSAGE = 'the account of the active owner cannot be blocked',
            CONSTRAINT = 'users_owner_stays_active';
    END IF;
    RETURN NEW;
END $$
"""

# the monthly partition jobs run as the owner of the table and may still move and archive rows
AUDIT_GUARD = """
CREATE OR REPLACE FUNCTION freya_audit_is_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT pg_has_role(current_user,
                       (SELECT relowner FROM pg_class WHERE oid = TG_RELID), 'MEMBER') THEN
        RAISE insufficient_privilege USING MESSAGE = 'audit rows cannot be changed or removed';
    END IF;
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END $$
"""

KEEP_AN_OWNER_TRIGGER = (
    "CREATE CONSTRAINT TRIGGER staff_members_keep_an_owner AFTER UPDATE OR DELETE "
    "ON staff_members DEFERRABLE INITIALLY DEFERRED "
    "FOR EACH ROW EXECUTE FUNCTION freya_keep_an_owner()"
)
OWNER_ACCOUNT_TRIGGER = (
    "CREATE TRIGGER users_owner_stays_active BEFORE UPDATE OF status, deleted_at ON users "
    "FOR EACH ROW EXECUTE FUNCTION freya_owner_account_stays()"
)
AUDIT_GUARD_TRIGGER = (
    "CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE ON audit_logs "
    "FOR EACH ROW EXECUTE FUNCTION freya_audit_is_append_only()"
)
