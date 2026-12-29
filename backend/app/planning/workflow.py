"""The durable planning workflow: ZIVA drafts a plan for an objective, then it is saved.

DBOS records each finished step. After a crash the workflow resumes at the first unfinished
step, so a plan that was drafted and paid for is not drafted again. The workflow's ID is fixed
per objective, so starting it twice runs it once.
"""

import logging
import uuid
from typing import Any

from dbos import DBOS, SetWorkflowID, WorkflowHandleAsync
from sqlalchemy import select

from app.activity.models import RunStatus
from app.clock import utcnow
from app.llm.adapter import ModelNotConfiguredError
from app.orchestration.runner import close_interrupted_runs, run_named_agent
from app.orchestration.runtime import get_runtime
from app.planning.models import Objective, ObjectiveStatus
from app.planning.schema import PlanDraft
from app.planning.service import mark_planning_failed, planning_prompt, save_plan
from app.projects.models import Project

logger = logging.getLogger(__name__)


@DBOS.step()
async def draft_plan(objective_id: str) -> dict[str, Any]:
    """Run ZIVA on the objective. Returns plain data, which DBOS stores as the step's result."""
    runtime = get_runtime()
    with runtime.sessions() as db:
        objective = db.get_one(Objective, uuid.UUID(objective_id))
        project = db.get_one(Project, objective.project_id)
        close_interrupted_runs(
            db, project_id=project.id, agent="ziva", objective_id=objective.id, task_id=None
        )
        outcome = await run_named_agent(
            db,
            agent="ziva",
            project_id=objective.project_id,
            objective_id=objective.id,
            prompt=planning_prompt(project, objective),
            model=runtime.model(),
            settings=runtime.settings,
            output_type=PlanDraft,
        )
    drafted = outcome.status == RunStatus.SUCCEEDED and outcome.output is not None
    return {
        "run_id": str(outcome.run_id),
        "plan": outcome.output if drafted else None,
        "error": None if drafted else (outcome.error or f"The run ended as {outcome.status}."),
    }


@DBOS.step()
async def record_plan(objective_id: str, drafted: dict[str, Any]) -> None:
    runtime = get_runtime()
    with runtime.sessions() as db:
        objective = db.get_one(Objective, uuid.UUID(objective_id))
        if drafted["plan"] is None:
            mark_planning_failed(db, objective=objective, error=drafted["error"])
            return
        save_plan(
            db,
            objective=objective,
            draft=PlanDraft.model_validate_json(drafted["plan"]),
            run_id=uuid.UUID(drafted["run_id"]),
            now=utcnow(),
        )


@DBOS.workflow()
async def plan_objective(objective_id: str) -> None:
    try:
        drafted = await draft_plan(objective_id)
    except ModelNotConfiguredError as error:
        drafted = _not_drafted(str(error))
    except Exception:
        logger.exception("Drafting the plan for objective %s failed", objective_id)
        drafted = _not_drafted("Planning stopped because of an internal error. It has been logged.")
    await record_plan(objective_id, drafted)


def _not_drafted(error: str) -> dict[str, Any]:
    return {"run_id": None, "plan": None, "error": error}


def workflow_id_for(objective_id: uuid.UUID) -> str:
    """Fixed per objective: DBOS runs a workflow ID once, so planning cannot run twice."""
    return f"plan-objective-{objective_id}"


async def start_planning(objective_id: uuid.UUID) -> WorkflowHandleAsync[None]:
    with SetWorkflowID(workflow_id_for(objective_id)):
        return await DBOS.start_workflow_async(plan_objective, str(objective_id))


async def start_unstarted_planning() -> None:
    """Start planning for objectives saved just before a crash, before their workflow began.

    Workflows that had begun are resumed by DBOS itself; starting those again does nothing.
    """
    with get_runtime().sessions() as db:
        waiting = list(
            db.scalars(select(Objective.id).where(Objective.status == ObjectiveStatus.PLANNING))
        )
    for objective_id in waiting:
        await start_planning(objective_id)
    if waiting:
        logger.info("Checked planning for %d objective(s) after start-up", len(waiting))
