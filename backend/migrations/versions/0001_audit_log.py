"""Append-only, hash-chained audit log.

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


UPGRADE = (
    r"""
CREATE SEQUENCE audit_log_id_seq;
""",
    r"""
CREATE TABLE audit_log (
    id           bigint      PRIMARY KEY,
    occurred_at  timestamptz NOT NULL,
    actor_type   text        NOT NULL CHECK (actor_type IN ('user', 'agent', 'system')),
    actor_id     text,
    project_id   uuid,
    action       text        NOT NULL CHECK (action <> ''),
    subject_type text,
    subject_id   text,
    details      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    prev_hash    text,
    hash         text        NOT NULL
);
""",
    r"""
ALTER SEQUENCE audit_log_id_seq OWNED BY audit_log.id;
""",
    r"""
CREATE INDEX audit_log_project_idx ON audit_log (project_id, id);
""",
    r"""
-- The hash covers every field and the previous entry's hash. jsonb text output and a
-- fixed UTC timestamp format make it independent of session settings.
CREATE FUNCTION audit_log_row_hash(p_prev_hash text, r audit_log) RETURNS text
LANGUAGE sql STABLE AS $$
    SELECT encode(sha256(convert_to(jsonb_build_array(
        p_prev_hash,
        r.id,
        to_char(r.occurred_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
        r.actor_type,
        r.actor_id,
        r.project_id,
        r.action,
        r.subject_type,
        r.subject_id,
        r.details
    )::text, 'UTF8')), 'hex')
$$;
""",
    r"""
-- Inserts are serialised by a transaction lock, so ids follow commit order and every
-- entry links to the one committed before it. The caller cannot set id, time or hashes.
CREATE FUNCTION audit_log_chain() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext('audit_log_chain'));
    NEW.id := nextval('audit_log_id_seq');
    NEW.occurred_at := now();
    SELECT hash INTO NEW.prev_hash FROM audit_log ORDER BY id DESC LIMIT 1;
    NEW.hash := audit_log_row_hash(NEW.prev_hash, NEW);
    RETURN NEW;
END
$$;
""",
    r"""
CREATE TRIGGER audit_log_chain BEFORE INSERT ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_log_chain();
""",
    r"""
CREATE FUNCTION audit_log_reject_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only: % is not allowed', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END
$$;
""",
    r"""
CREATE TRIGGER audit_log_no_update_or_delete BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_log_reject_change();
""",
    r"""
CREATE TRIGGER audit_log_no_truncate BEFORE TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit_log_reject_change();
""",
    r"""
CREATE FUNCTION audit_log_first_broken_id() RETURNS bigint
LANGUAGE plpgsql STABLE AS $$
DECLARE
    r audit_log;
    expected_prev text := NULL;
BEGIN
    FOR r IN SELECT * FROM audit_log ORDER BY id LOOP
        IF r.prev_hash IS DISTINCT FROM expected_prev
           OR r.hash IS DISTINCT FROM audit_log_row_hash(r.prev_hash, r) THEN
            RETURN r.id;
        END IF;
        expected_prev := r.hash;
    END LOOP;
    RETURN NULL;
END
$$;
""",
)

DOWNGRADE = (
    "DROP FUNCTION audit_log_first_broken_id()",
    "DROP FUNCTION audit_log_row_hash(text, audit_log)",
    "DROP TABLE audit_log",
    "DROP FUNCTION audit_log_reject_change()",
    "DROP FUNCTION audit_log_chain()",
)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
