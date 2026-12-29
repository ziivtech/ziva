"""Objectives: the CEO sets one, and ZIVA plans it in the background."""

import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, field_validator

from app.auth.dependencies import CurrentUser, DbSession
from app.clock import utcnow
from app.llm.dependencies import AgentModel
from app.planning.service import ObjectiveView, create_objective, list_objectives
from app.planning.workflow import start_planning
from app.projects.dependencies import CurrentProject

router = APIRouter(prefix="/api/projects/{project_id}/objectives", tags=["planning"])

PlanningStarter = Callable[[uuid.UUID], Awaitable[object]]


def get_planning_starter() -> PlanningStarter:
    """Tests replace this, so they can check the request without running the workflow."""
    return start_planning


class ObjectiveIn(BaseModel):
    text: str = Field(max_length=2000)

    @field_validator("text")
    @classmethod
    def text_is_not_blank(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("Write the objective first.")
        return text


@router.get("")
def get_objectives(project: CurrentProject, db: DbSession) -> list[dict[str, Any]]:
    return [objective_data(view) for view in list_objectives(db, project.id)]


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def set_objective(
    body: ObjectiveIn,
    project: CurrentProject,
    user: CurrentUser,
    db: DbSession,
    # Unused here, but refuses the objective up front when no model key is configured.
    _model: AgentModel,
    start: Annotated[PlanningStarter, Depends(get_planning_starter)],
) -> dict[str, Any]:
    objective = create_objective(db, project=project, author=user, text=body.text, now=utcnow())
    await start(objective.id)
    return objective_data(ObjectiveView(objective=objective, plan=None))


def objective_data(view: ObjectiveView) -> dict[str, Any]:
    objective, plan, approval = view.objective, view.plan, view.approval
    return {
        "id": str(objective.id),
        "text": objective.text,
        "status": objective.status,
        "error": objective.error,
        "created_at": objective.created_at.isoformat(),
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
        },
    }
