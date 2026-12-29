"""The durable work workflow: after the CEO approves a plan, its tasks are done in order.

Each task's agent gets its written brief and the documents of the tasks it waits on. A run
that does not finish is repaired at most twice; a task that still fails stops the tasks that
wait on it. DBOS records each finished step, so after a crash the work resumes at the task it
had reached, and a finished document is never written (or paid for) twice.
"""

import logging
import uuid
from typing import Any

from dbos import DBOS, SetWorkflowID, WorkflowHandleAsync
from sqlalchemy import select

from app.activity.models import RunStatus
from app.clock import utcnow
from app.orchestration.runner import close_interrupted_runs, run_named_agent
from app.orchestration.runtime import get_runtime
from app.planning.models import Objective, ObjectiveStatus, TaskStatus
from app.work.service import (
    MAX_REPAIR_ROUNDS,
    begin_work,
    finish_work,
    mark_running,
    save_document,
    stop_task,
    task_at,
    task_prompt,
    unfinished_dependency,
)

logger = logging.getLogger(__name__)

# What one attempt at a task came to.
DONE, SKIPPED, RETRY, STOP = "done", "skipped", "retry", "stop"


@DBOS.step()
async def begin(objective_id: str) -> list[int]:
    with get_runtime().sessions() as db:
        return begin_work(db, uuid.UUID(objective_id))


@DBOS.step()
async def attempt_task(
    objective_id: str, position: int, repair_round: int, last_error: str | None
) -> dict[str, Any]:
    runtime = get_runtime()
    with runtime.sessions() as db:
        task = task_at(db, uuid.UUID(objective_id), position)
        if task.status == TaskStatus.DONE:
            return {"outcome": DONE, "error": None}
        waiting_on = unfinished_dependency(db, task)
        if waiting_on is not None:
            error = f"Task {waiting_on}, which this task needs, did not finish."
            stop_task(db, task=task, status=TaskStatus.CANCELLED, error=error)
            return {"outcome": SKIPPED, "error": error}
        close_interrupted_runs(
            db,
            project_id=task.project_id,
            agent=task.agent,
            objective_id=task.objective_id,
            task_id=task.id,
        )
        mark_running(db, task)
        outcome = await run_named_agent(
            db,
            agent=task.agent,
            project_id=task.project_id,
            objective_id=task.objective_id,
            task_id=task.id,
            prompt=task_prompt(db, task, repair_round=repair_round, last_error=last_error),
            model=runtime.model(),
            settings=runtime.settings,
        )
        if outcome.status == RunStatus.SUCCEEDED and outcome.output and outcome.output.strip():
            save_document(
                db, task=task, run_id=outcome.run_id, content=outcome.output.strip(), now=utcnow()
            )
            return {"outcome": DONE, "error": None}
        error = outcome.error or f"The run ended as {outcome.status} without a document."
        # A refused budget will not change on a second try; anything else may.
        return {
            "outcome": STOP if outcome.status == RunStatus.BUDGET_REFUSED else RETRY,
            "error": error,
        }


@DBOS.step()
async def give_up(objective_id: str, position: int, error: str) -> None:
    with get_runtime().sessions() as db:
        task = task_at(db, uuid.UUID(objective_id), position)
        stop_task(db, task=task, status=TaskStatus.FAILED, error=error)


@DBOS.step()
async def finish(objective_id: str) -> None:
    with get_runtime().sessions() as db:
        finish_work(db, uuid.UUID(objective_id))


@DBOS.workflow()
async def do_approved_plan(objective_id: str) -> None:
    for position in await begin(objective_id):
        await _do_task(objective_id, position)
    await finish(objective_id)


async def _do_task(objective_id: str, position: int) -> None:
    last_error: str | None = None
    for repair_round in range(MAX_REPAIR_ROUNDS + 1):
        try:
            result = await attempt_task(objective_id, position, repair_round, last_error)
        except Exception:
            logger.exception("Task %s of objective %s failed", position, objective_id)
            result = {
                "outcome": STOP,
                "error": "An internal error stopped this task. It is logged.",
            }
        if result["outcome"] in (DONE, SKIPPED):
            return
        last_error = result["error"]
        if result["outcome"] == STOP:
            break
    await give_up(objective_id, position, last_error or "The task did not finish.")


def workflow_id_for(objective_id: uuid.UUID) -> str:
    """Fixed per objective: DBOS runs a workflow ID once, so approved work cannot run twice."""
    return f"work-objective-{objective_id}"


async def start_work(objective_id: uuid.UUID) -> WorkflowHandleAsync[None]:
    with SetWorkflowID(workflow_id_for(objective_id)):
        return await DBOS.start_workflow_async(do_approved_plan, str(objective_id))


async def start_unstarted_work() -> None:
    """Start work approved just before a crash. Work already under way is resumed by DBOS."""
    with get_runtime().sessions() as db:
        approved = list(
            db.scalars(
                select(Objective.id).where(
                    Objective.status.in_([ObjectiveStatus.APPROVED, ObjectiveStatus.WORKING])
                )
            )
        )
    for objective_id in approved:
        await start_work(objective_id)
