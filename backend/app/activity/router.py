"""The command centre, the activity page and the audit log page.

These lists span projects, because the CEO oversees all of them. Each item names its project,
and the activity and audit lists can be narrowed to one project.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.activity.service import get_run, list_runs, overview
from app.audit.models import AuditEntry
from app.auth.dependencies import CurrentUser, DbSession
from app.clock import utcnow
from app.config import get_settings
from app.projects.models import Project

router = APIRouter(prefix="/api", tags=["activity"])

PageSize = Annotated[int, Query(ge=1, le=200)]


@router.get("/overview")
def get_overview(_user: CurrentUser, db: DbSession) -> dict[str, Any]:
    return overview(db, get_settings(), utcnow())


@router.get("/activity")
def get_activity(
    _user: CurrentUser,
    db: DbSession,
    project_id: uuid.UUID | None = None,
    before: datetime | None = None,
    limit: PageSize = 50,
) -> list[dict[str, Any]]:
    return list_runs(db, project_id=project_id, before=before, limit=limit)


@router.get("/activity/{run_id}")
def get_activity_run(run_id: uuid.UUID, _user: CurrentUser, db: DbSession) -> dict[str, Any]:
    run = get_run(db, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Run not found.")
    return run


@router.get("/audit")
def get_audit(
    _user: CurrentUser,
    db: DbSession,
    project_id: uuid.UUID | None = None,
    before_id: int | None = None,
    limit: PageSize = 100,
) -> list[dict[str, Any]]:
    """Audit entries, newest first. Entries are never changed; `hash` chains each to the last."""
    query = (
        select(AuditEntry, Project.name)
        .outerjoin(Project, Project.id == AuditEntry.project_id)
        .order_by(AuditEntry.id.desc())
        .limit(limit)
    )
    if project_id is not None:
        query = query.where(AuditEntry.project_id == project_id)
    if before_id is not None:
        query = query.where(AuditEntry.id < before_id)
    return [
        {
            "id": entry.id,
            "occurred_at": entry.occurred_at.isoformat(),
            "actor_type": entry.actor_type,
            "actor_id": entry.actor_id,
            "action": entry.action,
            "project": None
            if entry.project_id is None
            else {"id": str(entry.project_id), "name": project_name},
            "subject_type": entry.subject_type,
            "subject_id": entry.subject_id,
            "details": entry.details,
            "hash": entry.hash,
        }
        for entry, project_name in db.execute(query).all()
    ]
