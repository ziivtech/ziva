"""What ZIVA is doing and has done: the command centre summary, and the run history."""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.approvals.models import Approval, ApprovalStatus
from app.budgets.service import month_start
from app.config import Settings
from app.instructions.loader import ACTIVE_AGENTS
from app.planning.models import Document, Objective, Task
from app.projects.models import Project

RECENT_DOCUMENTS = 5
WAITING_SHOWN = 5
RESULT_PREVIEW_CHARS = 280


def overview(db: Session, settings: Settings, now: datetime) -> dict[str, Any]:
    """Everything on the home screen, read from the records: nothing here is made up."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month = month_start(now)
    month_by_agent = dict(
        db.execute(
            select(AgentRun.agent, func.sum(AgentRun.cost_usd))
            .where(AgentRun.started_at >= month)
            .group_by(AgentRun.agent)
        ).all()
    )
    working = _working_runs(db, settings, now)
    return {
        "now": now.isoformat(),
        "spend": {
            "today_usd": str(_spent_since(db, today)),
            "month_usd": str(_spent_since(db, month)),
            "month_limit_usd": str(settings.budget_month_usd),
        },
        "agents": [
            {
                "agent": agent,
                "working_on": next((run for run in working if run["agent"] == agent), None),
                "month_usd": str(month_by_agent.get(agent) or Decimal(0)),
            }
            for agent in ACTIVE_AGENTS
        ],
        "waiting": _waiting_approvals(db),
        "documents": _recent_documents(db),
    }


def _spent_since(db: Session, start: datetime) -> Decimal:
    total = db.scalar(select(func.sum(AgentRun.cost_usd)).where(AgentRun.started_at >= start))
    return total or Decimal(0)


def _working_runs(db: Session, settings: Settings, now: datetime) -> list[dict[str, Any]]:
    """Runs going on now. A run older than its time limit was cut off, so it is left out."""
    longest_possible_run = timedelta(seconds=settings.run_timeout_seconds + 60)
    rows = db.execute(
        select(AgentRun, Project.name, Task.title)
        .join(Project, Project.id == AgentRun.project_id)
        .outerjoin(Task, Task.id == AgentRun.task_id)
        .where(
            AgentRun.status == RunStatus.RUNNING,
            AgentRun.started_at > now - longest_possible_run,
        )
        .order_by(AgentRun.started_at)
    ).all()
    return [
        {
            "agent": run.agent,
            "project": {"id": str(run.project_id), "name": project_name},
            "doing": task_title or _doing_without_task(run),
            "started_at": run.started_at.isoformat(),
        }
        for run, project_name, task_title in rows
    ]


def _doing_without_task(run: AgentRun) -> str:
    return "Drafting a plan" if run.objective_id else "Replying in chat"


def _waiting_approvals(db: Session) -> dict[str, Any]:
    pending = (Approval.status == ApprovalStatus.PENDING,)
    count = db.scalar(select(func.count()).select_from(Approval).where(*pending)) or 0
    rows = db.execute(
        select(Approval, Project.name)
        .join(Project, Project.id == Approval.project_id)
        .where(*pending)
        .order_by(Approval.expires_at)
        .limit(WAITING_SHOWN)
    ).all()
    return {
        "count": count,
        "items": [
            {
                "id": str(approval.id),
                "title": approval.title,
                "expires_at": approval.expires_at.isoformat(),
                "project": {"id": str(approval.project_id), "name": project_name},
            }
            for approval, project_name in rows
        ],
    }


def _recent_documents(db: Session) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Document, Project.name, Objective.text)
        .join(Project, Project.id == Document.project_id)
        .join(Objective, Objective.id == Document.objective_id)
        .order_by(Document.created_at.desc())
        .limit(RECENT_DOCUMENTS)
    ).all()
    return [
        {
            "id": str(document.id),
            "title": document.title,
            "agent": document.agent,
            "objective": objective_text,
            "project": {"id": str(document.project_id), "name": project_name},
            "created_at": document.created_at.isoformat(),
        }
        for document, project_name, objective_text in rows
    ]


def list_runs(
    db: Session,
    *,
    project_id: uuid.UUID | None,
    before: datetime | None,
    limit: int,
) -> list[dict[str, Any]]:
    """Runs, newest first, optionally for one project and before a time (for the next page)."""
    query = (
        select(AgentRun, Project.name, Task.title, Objective.text)
        .join(Project, Project.id == AgentRun.project_id)
        .outerjoin(Task, Task.id == AgentRun.task_id)
        .outerjoin(Objective, Objective.id == AgentRun.objective_id)
        .order_by(AgentRun.started_at.desc(), AgentRun.id)
        .limit(limit)
    )
    if project_id is not None:
        query = query.where(AgentRun.project_id == project_id)
    if before is not None:
        query = query.where(AgentRun.started_at < before)
    return [
        run_data(run, project_name, task_title, objective_text, full=False)
        for run, project_name, task_title, objective_text in db.execute(query).all()
    ]


def get_run(db: Session, run_id: uuid.UUID) -> dict[str, Any] | None:
    row = db.execute(
        select(AgentRun, Project.name, Task.title, Objective.text)
        .join(Project, Project.id == AgentRun.project_id)
        .outerjoin(Task, Task.id == AgentRun.task_id)
        .outerjoin(Objective, Objective.id == AgentRun.objective_id)
        .where(AgentRun.id == run_id)
    ).first()
    if row is None:
        return None
    run, project_name, task_title, objective_text = row
    return run_data(run, project_name, task_title, objective_text, full=True)


def run_data(
    run: AgentRun,
    project_name: str,
    task_title: str | None,
    objective_text: str | None,
    *,
    full: bool,
) -> dict[str, Any]:
    result = run.result or ""
    return {
        "id": str(run.id),
        "project": {"id": str(run.project_id), "name": project_name},
        "agent": run.agent,
        "agent_version": run.agent_version,
        "model": run.model,
        "status": run.status,
        "objective": objective_text,
        "task": task_title,
        "requests": run.requests,
        "input_tokens": run.input_tokens,
        "output_tokens": run.output_tokens,
        "cache_read_tokens": run.cache_read_tokens,
        "cache_write_tokens": run.cache_write_tokens,
        "cost_usd": str(run.cost_usd),
        "cost_limit_usd": str(run.cost_limit_usd),
        "started_at": run.started_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "error": run.error,
        "result": result if full else result[:RESULT_PREVIEW_CHARS],
        "result_is_cut": not full and len(result) > RESULT_PREVIEW_CHARS,
    }
