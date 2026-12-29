"""Objectives and their plans: creating them, saving what ZIVA drafts, and reporting status."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun
from app.approvals.models import Approval, ApprovalKind, ApprovalStatus
from app.approvals.service import content_hash, request_approval
from app.audit.models import ActorType
from app.audit.service import record
from app.auth.models import User
from app.planning.models import Document, Objective, ObjectiveStatus, Plan, Task, TaskStatus
from app.planning.schema import PlanDraft
from app.projects.models import Project

# How many recent objectives ZIVA is told about in chat.
STATUS_OBJECTIVES = 5


def create_objective(
    db: Session, *, project: Project, author: User, text: str, now: datetime
) -> Objective:
    objective = Objective(
        project_id=project.id,
        text=text.strip(),
        status=ObjectiveStatus.PLANNING,
        created_by="ceo",
        created_at=now,
    )
    db.add(objective)
    db.flush()
    record(
        db,
        actor_type=ActorType.USER,
        actor_id=str(author.id),
        project_id=project.id,
        action="objective.created",
        subject_type="objective",
        subject_id=str(objective.id),
        details={"text": objective.text},
    )
    db.commit()
    return objective


def planning_prompt(project: Project, objective: Objective) -> str:
    parts = [f"Project: {project.name}"]
    if project.description:
        parts.append(f"Project description: {project.description}")
    parts.append(f"The CEO's objective:\n{objective.text}")
    parts.append("Write the plan for this objective.")
    return "\n\n".join(parts)


def save_plan(
    db: Session, *, objective: Objective, draft: PlanDraft, run_id: uuid.UUID, now: datetime
) -> Plan:
    """Save the plan with its tasks and ask the CEO to approve it, all in one transaction.

    Saving twice for the same objective returns the plan already saved, so a workflow step
    that is retried after a crash cannot create a second plan.
    """
    existing = db.scalar(select(Plan).where(Plan.objective_id == objective.id))
    if existing is not None:
        return existing
    content = draft.model_dump(mode="json")
    plan = Plan(
        objective_id=objective.id,
        project_id=objective.project_id,
        summary=draft.summary,
        content=content,
        content_hash=content_hash(content),
        run_id=run_id,
        created_at=now,
    )
    db.add(plan)
    db.flush()
    for position, planned in enumerate(draft.tasks, start=1):
        db.add(
            Task(
                plan_id=plan.id,
                objective_id=objective.id,
                project_id=objective.project_id,
                position=position,
                agent=planned.agent,
                title=planned.title,
                brief=planned.brief,
                done_when=planned.done_when,
                depends_on=planned.depends_on,
                status=TaskStatus.PROPOSED,
                created_at=now,
            )
        )
    objective.status = ObjectiveStatus.AWAITING_APPROVAL
    record(
        db,
        actor_type=ActorType.AGENT,
        actor_id="ziva",
        project_id=objective.project_id,
        action="plan.drafted",
        subject_type="plan",
        subject_id=str(plan.id),
        details={"objective_id": str(objective.id), "tasks": len(draft.tasks)},
    )
    request_approval(
        db,
        project_id=objective.project_id,
        objective_id=objective.id,
        kind=ApprovalKind.PLAN,
        subject_id=plan.id,
        title=f"Plan: {objective.text[:100]}",
        hashed_content=plan.content_hash,
        now=now,
    )
    db.commit()
    return plan


def mark_planning_failed(db: Session, *, objective: Objective, error: str) -> None:
    if objective.status != ObjectiveStatus.PLANNING:
        return
    objective.status = ObjectiveStatus.FAILED
    objective.error = error
    record(
        db,
        actor_type=ActorType.SYSTEM,
        project_id=objective.project_id,
        action="objective.planning_failed",
        subject_type="objective",
        subject_id=str(objective.id),
        details={"error": error},
    )
    db.commit()


@dataclass(frozen=True)
class ObjectiveView:
    objective: Objective
    plan: Plan | None
    tasks: list[Task] = field(default_factory=list)
    approval: Approval | None = None
    # What drafting the plan cost, and what everything for this objective has cost so far.
    cost_usd: Decimal | None = None
    total_cost_usd: Decimal = Decimal(0)
    documents: dict[uuid.UUID, Document] = field(default_factory=dict)


def list_objectives(
    db: Session, project_id: uuid.UUID, limit: int | None = None
) -> list[ObjectiveView]:
    """The project's objectives, newest first, each with its plan, tasks and approval."""
    query = (
        select(Objective)
        .where(Objective.project_id == project_id)
        .order_by(Objective.created_at.desc(), Objective.id)
    )
    if limit is not None:
        query = query.limit(limit)
    return objective_views(db, list(db.scalars(query)))


def objective_views(db: Session, objectives: list[Objective]) -> list[ObjectiveView]:
    """Each objective with its plan, tasks, approval and planning cost, in the given order."""
    ids = [objective.id for objective in objectives]
    plans = {
        plan.objective_id: plan
        for plan in db.scalars(select(Plan).where(Plan.objective_id.in_(ids)))
    }
    tasks: dict[uuid.UUID, list[Task]] = {}
    for task in db.scalars(select(Task).where(Task.objective_id.in_(ids)).order_by(Task.position)):
        tasks.setdefault(task.objective_id, []).append(task)
    approvals = {
        approval.objective_id: approval
        for approval in db.scalars(
            select(Approval).where(
                Approval.objective_id.in_(ids), Approval.kind == ApprovalKind.PLAN
            )
        )
    }
    runs = {
        run.id: run
        for run in db.scalars(
            select(AgentRun).where(AgentRun.id.in_([plan.run_id for plan in plans.values()]))
        )
    }
    totals: dict[uuid.UUID | None, Decimal] = {
        objective_id: total
        for objective_id, total in db.execute(
            select(AgentRun.objective_id, func.sum(AgentRun.cost_usd))
            .where(AgentRun.objective_id.in_(ids))
            .group_by(AgentRun.objective_id)
        )
    }
    documents: dict[uuid.UUID, dict[uuid.UUID, Document]] = {}
    for document in db.scalars(select(Document).where(Document.objective_id.in_(ids))):
        documents.setdefault(document.objective_id, {})[document.task_id] = document
    return [
        ObjectiveView(
            objective=objective,
            plan=plans.get(objective.id),
            tasks=tasks.get(objective.id, []),
            approval=approvals.get(objective.id),
            cost_usd=_plan_cost(plans.get(objective.id), runs),
            total_cost_usd=totals.get(objective.id) or Decimal(0),
            documents=documents.get(objective.id, {}),
        )
        for objective in objectives
    ]


def _plan_cost(plan: Plan | None, runs: dict[uuid.UUID, AgentRun]) -> Decimal | None:
    run = runs.get(plan.run_id) if plan else None
    return run.cost_usd if run else None


def project_status_text(db: Session, project_id: uuid.UUID) -> str:
    """What is really happening in the project, from the database, for ZIVA's chat prompt.

    ZIVA may only describe work listed here, so it cannot claim progress that did not happen.
    """
    views = list_objectives(db, project_id, limit=STATUS_OBJECTIVES)
    if not views:
        return (
            "No objectives have been set in this project yet. No plans exist and no work has run."
        )
    lines = []
    for view in views:
        lines.append(f'- Objective "{view.objective.text}": {_status_words(view)}')
        for task in view.tasks:
            lines.append(
                f"  - Task {task.position} ({task.agent.upper()}): {task.title}: {task.status}"
            )
    return "\n".join(lines)


def _status_words(view: ObjectiveView) -> str:
    status = view.objective.status
    if status == ObjectiveStatus.PLANNING:
        return "ZIVA is drafting the plan."
    if status == ObjectiveStatus.FAILED:
        return "it failed: " + (view.objective.error or "see the project page.")
    if status == ObjectiveStatus.AWAITING_APPROVAL:
        pending = view.approval is not None and view.approval.status == ApprovalStatus.PENDING
        return "plan drafted, waiting for the CEO's approval." if pending else "plan drafted."
    if status == ObjectiveStatus.WORKING:
        return "the CEO approved the plan and the agents are doing the tasks."
    if status == ObjectiveStatus.DONE:
        return "every task is done and its document written."
    if status == ObjectiveStatus.REJECTED:
        return "the CEO rejected the plan."
    if status == ObjectiveStatus.EXPIRED:
        return "the plan was not approved within 24 hours and has expired."
    return "the CEO approved the plan."


def objective_data(view: ObjectiveView) -> dict[str, Any]:
    objective, plan, approval = view.objective, view.plan, view.approval
    return {
        "id": str(objective.id),
        "text": objective.text,
        "status": objective.status,
        "error": objective.error,
        "created_at": objective.created_at.isoformat(),
        "total_cost_usd": str(view.total_cost_usd),
        "plan": None
        if plan is None
        else {
            "id": str(plan.id),
            "summary": plan.summary,
            "cost_usd": str(view.cost_usd) if view.cost_usd is not None else None,
            "tasks": [
                {
                    "position": task.position,
                    "agent": task.agent,
                    "title": task.title,
                    "brief": task.brief,
                    "done_when": task.done_when,
                    "depends_on": task.depends_on,
                    "status": task.status,
                    "error": task.error,
                    "document": _document_data(view.documents.get(task.id)),
                }
                for task in view.tasks
            ],
        },
        "approval": None
        if approval is None
        else {
            "id": str(approval.id),
            "status": approval.status,
            "expires_at": approval.expires_at.isoformat(),
            # Sent back with the decision, so it applies only to the plan that was shown.
            "content_hash": approval.content_hash,
        },
    }


def _document_data(document: Document | None) -> dict[str, Any] | None:
    if document is None:
        return None
    return {
        "id": str(document.id),
        "title": document.title,
        "content": document.content,
        "created_at": document.created_at.isoformat(),
    }
