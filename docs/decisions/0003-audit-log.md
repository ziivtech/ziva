# 0003: Append-only audit log

- **Status:** accepted
- **Date:** 2026-12-29

## Decision

- One `audit_log` table. Entries are written in the same transaction as the action they record (`app.audit.record`), so an action and its entry are saved together or not at all.
- **The database enforces append-only.** Triggers reject `UPDATE`, `DELETE` and `TRUNCATE` with the error "audit_log is append-only".
- **Hash chain.** On insert, a trigger sets the id, the time and `prev_hash`, then computes `hash` (SHA-256 over all fields and the previous hash). Callers cannot forge any of these.
- Inserts take a transaction lock, so ids follow commit order and each entry links to the one committed before it.
- `audit_log_first_broken_id()` recomputes the chain and returns the first entry that does not match. `app.audit.first_broken_entry_id` wraps it.
- `project_id` has no foreign key. Audit entries must outlive whatever they describe.

## Database access

- SQLAlchemy 2 (synchronous) with psycopg 3. Migrations are hand-written with Alembic, in `backend/migrations/versions/`.
- The backend applies migrations when it starts.
- Every migration must have a working downgrade, and a test runs downgrade then upgrade.

## Limits

- The database owner can still disable the triggers. The hash chain makes that tampering detectable, not impossible. Before production, the app should connect as a role that has only `INSERT` and `SELECT` on `audit_log`.
- The insert lock serialises transactions that write audit entries. That is fine for one CEO account. Revisit if many users write at once.
- If a column is added to `audit_log`, update `audit_log_row_hash` in the same migration.
