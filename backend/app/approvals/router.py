"""The approvals page, and the CEO's decisions."""

import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.approvals.models import Approval, ApprovalKind, ApprovalStatus
from app.approvals.service import ApprovalError, Decision, decide, expire_overdue
from app.auth.dependencies import CurrentUser, DbSession
from app.clock import utcnow
from app.planning.models import Objective
from app.planning.service import objective_data, objective_views
from app.projects.dependencies import CurrentProject
from app.projects.models import Project
from app.work.workflow import start_work

router = APIRouter(tags=["approvals"])

# Decided approvals shown under "Decided", newest first.
RECENT_DECIDED = 20

WorkStarter = Callable[[uuid.UUID], Awaitable[object]]


def get_work_starter() -> WorkStarter:
    """Tests replace this, so they can check a decision without the agents running."""
    return start_work


class DecisionIn(BaseModel):
    decision: Decision
    content_hash: str = Field(min_length=64, max_length=64)


@router.get("/api/approvals")
def list_approvals(_user: CurrentUser, db: DbSession) -> list[dict[str, Any]]:
    """Every project's approvals in one place: all that wait, then the latest decided.

    The one list that spans projects, because the CEO decides for all of them. Each item
    names its project, and decisions are made through that project's own endpoint.
    """
    expire_overdue(db, utcnow())
    waiting = db.scalars(
        select(Approval)
        .where(Approval.status == ApprovalStatus.PENDING)
        .order_by(Approval.expires_at)
    ).all()
    decided = db.scalars(
        select(Approval)
        .where(Approval.status != ApprovalStatus.PENDING)
        .order_by(Approval.created_at.desc())
        .limit(RECENT_DECIDED)
    ).all()
    return [approval_data(db, approval) for approval in [*waiting, *decided]]


@router.post("/api/projects/{project_id}/approvals/{approval_id}/decision")
async def decide_approval(
    approval_id: uuid.UUID,
    body: DecisionIn,
    project: CurrentProject,
    user: CurrentUser,
    db: DbSession,
    start: Annotated[WorkStarter, Depends(get_work_starter)],
) -> dict[str, Any]:
    try:
        approval = decide(
            db,
            project_id=project.id,
            approval_id=approval_id,
            decision=body.decision,
            shown_hash=body.content_hash,
            user=user,
            now=utcnow(),
        )
    except ApprovalError as error:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error)) from error
    if approval is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Approval not found.")
    approved = approval.status == ApprovalStatus.APPROVED
    if approved and approval.kind == ApprovalKind.PLAN and approval.objective_id is not None:
        await start(approval.objective_id)
    return approval_data(db, approval)


def approval_data(db: DbSession, approval: Approval) -> dict[str, Any]:
    project = db.get_one(Project, approval.project_id)
    objective = db.get(Objective, approval.objective_id) if approval.objective_id else None
    views = objective_views(db, [objective]) if objective else []
    return {
        "id": str(approval.id),
        "kind": approval.kind,
        "title": approval.title,
        "status": approval.status,
        "content_hash": approval.content_hash,
        "created_at": approval.created_at.isoformat(),
        "expires_at": approval.expires_at.isoformat(),
        "decided_at": approval.decided_at.isoformat() if approval.decided_at else None,
        "project": {"id": str(project.id), "name": project.name},
        "objective": objective_data(views[0]) if views else None,
    }
