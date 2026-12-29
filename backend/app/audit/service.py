import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.audit.models import ActorType, AuditEntry


def record(
    session: Session,
    *,
    actor_type: ActorType,
    action: str,
    actor_id: str | None = None,
    project_id: uuid.UUID | None = None,
    subject_type: str | None = None,
    subject_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditEntry:
    """Add an audit entry to the caller's transaction.

    This does not commit: the entry is saved together with the action it describes, or
    not at all.
    """
    entry = AuditEntry(
        actor_type=actor_type.value,
        actor_id=actor_id,
        project_id=project_id,
        action=action,
        subject_type=subject_type,
        subject_id=subject_id,
        details=details or {},
    )
    session.add(entry)
    session.flush()
    return entry


def first_broken_entry_id(session: Session) -> int | None:
    """Return the id of the first entry whose hash chain does not check out, or None."""
    result: int | None = session.execute(text("SELECT audit_log_first_broken_id()")).scalar_one()
    return result
