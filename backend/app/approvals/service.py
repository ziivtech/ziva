"""Approval requests: asking the CEO, and the CEO's decision.

An approval applies to the exact content the CEO was shown (its hash must match), can be
decided once, and expires 24 hours after it was requested. All three are checked here, with
the approval's row locked, so two decisions arriving together cannot both succeed.
"""

import hashlib
import json
import uuid
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.approvals.models import Approval, ApprovalKind, ApprovalStatus
from app.audit.models import ActorType
from app.audit.service import record
from app.auth.models import User
from app.planning.models import Objective, ObjectiveStatus, Plan, Task, TaskStatus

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


class Decision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class ApprovalError(Exception):
    """The decision cannot be applied. The message is shown to the CEO."""


def decide(
    db: Session,
    *,
    project_id: uuid.UUID,
    approval_id: uuid.UUID,
    decision: Decision,
    shown_hash: str,
    user: User,
    now: datetime,
) -> Approval | None:
    """Apply the CEO's decision. Returns None if there is no such approval in the project."""
    approval = db.scalar(
        select(Approval)
        .where(Approval.id == approval_id, Approval.project_id == project_id)
        .with_for_update()
    )
    if approval is None:
        return None
    if approval.status == ApprovalStatus.PENDING and now >= approval.expires_at:
        _expire(db, approval)
        db.commit()
    if approval.status == ApprovalStatus.EXPIRED:
        raise ApprovalError("This approval expired. Ask ZIVA for a new plan.")
    if approval.status != ApprovalStatus.PENDING:
        raise ApprovalError(f"This was already {approval.status}.")
    if shown_hash != approval.content_hash or _current_hash(db, approval) != approval.content_hash:
        raise ApprovalError("What you were shown is not what is waiting. Reload and check again.")

    approved = decision == Decision.APPROVE
    approval.status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
    approval.decided_at = now
    approval.decided_by = user.id
    _settle_plan(
        db,
        approval,
        ObjectiveStatus.APPROVED if approved else ObjectiveStatus.REJECTED,
        TaskStatus.WAITING if approved else TaskStatus.CANCELLED,
    )
    record(
        db,
        actor_type=ActorType.USER,
        actor_id=str(user.id),
        project_id=approval.project_id,
        action=f"approval.{approval.status}",
        subject_type="approval",
        subject_id=str(approval.id),
        details={"kind": str(approval.kind), "subject_id": str(approval.subject_id)},
    )
    db.commit()
    return approval


def expire_overdue(db: Session, now: datetime) -> None:
    """Mark approvals past their lifetime as expired. Called before approvals are shown."""
    overdue = db.scalars(
        select(Approval)
        .where(Approval.status == ApprovalStatus.PENDING, Approval.expires_at <= now)
        .with_for_update(skip_locked=True)
    ).all()
    for approval in overdue:
        _expire(db, approval)
    if overdue:
        db.commit()


def _expire(db: Session, approval: Approval) -> None:
    approval.status = ApprovalStatus.EXPIRED
    _settle_plan(db, approval, ObjectiveStatus.EXPIRED, TaskStatus.CANCELLED)
    record(
        db,
        actor_type=ActorType.SYSTEM,
        project_id=approval.project_id,
        action="approval.expired",
        subject_type="approval",
        subject_id=str(approval.id),
        details={"kind": str(approval.kind), "subject_id": str(approval.subject_id)},
    )


def _current_hash(db: Session, approval: Approval) -> str | None:
    """The hash of the plan as stored now. Plans cannot change, but this is checked anyway."""
    plan = db.get(Plan, approval.subject_id)
    return content_hash(plan.content) if plan else None


def _settle_plan(
    db: Session, approval: Approval, objective_status: ObjectiveStatus, task_status: TaskStatus
) -> None:
    if approval.objective_id is None:
        return
    objective = db.get_one(Objective, approval.objective_id)
    objective.status = objective_status
    db.execute(
        update(Task)
        .where(Task.plan_id == approval.subject_id, Task.status == TaskStatus.PROPOSED)
        .values(status=task_status)
    )
