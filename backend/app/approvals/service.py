"""Creating approval requests. Deciding them (approve, reject, expiry) is added in step 10."""

import hashlib
import json
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.approvals.models import Approval, ApprovalKind, ApprovalStatus
from app.audit.models import ActorType
from app.audit.service import record

APPROVAL_LIFETIME = timedelta(hours=24)


def content_hash(content: Any) -> str:
    """A fingerprint of exactly this content: key order and spacing make no difference."""
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def request_approval(
    db: Session,
    *,
    project_id: uuid.UUID,
    objective_id: uuid.UUID | None,
    kind: ApprovalKind,
    subject_id: uuid.UUID,
    title: str,
    hashed_content: str,
    now: datetime,
) -> Approval:
    """Ask the CEO to decide. The caller commits, together with what is being approved."""
    approval = Approval(
        project_id=project_id,
        objective_id=objective_id,
        kind=kind,
        subject_id=subject_id,
        title=title,
        content_hash=hashed_content,
        status=ApprovalStatus.PENDING,
        expires_at=now + APPROVAL_LIFETIME,
        created_at=now,
    )
    db.add(approval)
    db.flush()
    record(
        db,
        actor_type=ActorType.SYSTEM,
        project_id=project_id,
        action="approval.requested",
        subject_type="approval",
        subject_id=str(approval.id),
        details={"kind": str(kind), "subject_id": str(subject_id), "title": title},
    )
    return approval
