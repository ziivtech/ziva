"""Objectives: the CEO sets one, and ZIVA plans it in the background."""

import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, field_validator

from app.approvals.service import expire_overdue
from app.auth.dependencies import CurrentUser, DbSession
from app.clock import utcnow
from app.llm.dependencies import AgentModel
from app.planning.service import (
    ObjectiveView,
    create_objective,
    list_objectives,
    objective_data,
)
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
    expire_overdue(db, utcnow())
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
