"""Objectives and their plans: creating them, saving what ZIVA drafts, and reporting status."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun
from app.approvals.models import Approval, ApprovalKind, ApprovalStatus
from app.approvals.service import content_hash, request_approval
from app.audit.models import ActorType
from app.audit.service import record
from app.auth.models import User
from app.planning.models import Objective, ObjectiveStatus, Plan, Task, TaskStatus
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
    cost_usd: Decimal | None = None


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
    objectives = list(db.scalars(query))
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
    return [
        ObjectiveView(
            objective=objective,
            plan=plans.get(objective.id),
            tasks=tasks.get(objective.id, []),
            approval=approvals.get(objective.id),
            cost_usd=_plan_cost(plans.get(objective.id), runs),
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
        return "planning failed."
    if status == ObjectiveStatus.AWAITING_APPROVAL:
        pending = view.approval is not None and view.approval.status == ApprovalStatus.PENDING
        return "plan drafted, waiting for the CEO's approval." if pending else "plan drafted."
    if status == ObjectiveStatus.REJECTED:
        return "the CEO rejected the plan."
    return "the CEO approved the plan."
