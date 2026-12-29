"""Planning: an objective becomes a saved plan waiting for approval, durably and only once."""

import json
import uuid
from collections.abc import Callable, Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.approvals.models import Approval, ApprovalStatus
from app.approvals.service import content_hash
from app.audit.models import AuditEntry
from app.clock import utcnow
from app.llm.adapter import ModelNotConfiguredError
from app.llm.dependencies import get_model
from app.llm.fake import FakeModel
from app.main import app
from app.planning.models import Objective, ObjectiveStatus, Plan, Task, TaskStatus
from app.planning.router import get_planning_starter
from app.planning.schema import PlanDraft
from app.planning.service import create_objective, project_status_text, save_plan
from app.planning.workflow import start_planning, start_unstarted_planning
from app.projects.models import Project
from app.projects.service import create_project
from tests.conftest import Ceo

pytestmark = pytest.mark.usefixtures("workflow_engine")

OBJECTIVE = "Plan a school fees reminder feature"

PLAN: dict[str, Any] = {
    "summary": "Requirements and a design for SMS reminders to parents about unpaid fees.",
    "tasks": [
        {
            "agent": "nyansa",
            "title": "Requirements",
            "brief": "Write the requirements for reminding parents about unpaid school fees.",
            "done_when": "Requirements with acceptance criteria.",
            "depends_on": [],
        },
        {
            "agent": "ananse",
            "title": "Design",
            "brief": "Design the reminder feature from NYANSA's requirements document.",
            "done_when": "A design with data model and screens.",
            "depends_on": [1],
        },
    ],
}

Background = Callable[[Model | Exception], None]


@pytest.fixture
def project(db_session: Session, ceo: Ceo) -> Project:
    return create_project(db_session, creator=ceo.user, name="School fees", description="")


@pytest.fixture
def objective(db_session: Session, project: Project, ceo: Ceo) -> Objective:
    return create_objective(
        db_session, project=project, author=ceo.user, text=OBJECTIVE, now=utcnow()
    )


async def plan(objective: Objective) -> None:
    handle = await start_planning(objective.id)
    await handle.get_result()


def audit_actions(db: Session, project: Project) -> list[str]:
    query = select(AuditEntry.action).where(AuditEntry.project_id == project.id)
    return list(db.scalars(query.order_by(AuditEntry.id)))


@pytest.mark.anyio
async def test_a_drafted_plan_is_saved_and_waits_for_approval(
    db_session: Session, project: Project, objective: Objective, background: Background
) -> None:
    model = FakeModel([json.dumps(PLAN)])
    background(model)

    await plan(objective)

    db_session.refresh(objective)
    assert objective.status == ObjectiveStatus.AWAITING_APPROVAL
    saved = db_session.scalars(select(Plan).where(Plan.objective_id == objective.id)).one()
    assert saved.summary == PLAN["summary"]
    assert saved.content_hash == content_hash(PLAN)
    tasks = list(db_session.scalars(select(Task).where(Task.plan_id == saved.id)))
    assert [(task.position, task.agent, task.depends_on) for task in tasks] == [
        (1, "nyansa", []),
        (2, "ananse", [1]),
    ]
    assert {task.status for task in tasks} == {TaskStatus.PROPOSED}
    approval = db_session.scalars(select(Approval).where(Approval.subject_id == saved.id)).one()
    assert approval.status == ApprovalStatus.PENDING
    assert approval.content_hash == saved.content_hash
    assert approval.expires_at - approval.created_at == timedelta(hours=24)
    run = db_session.get_one(AgentRun, saved.run_id)
    assert (run.agent, run.objective_id, run.status) == ("ziva", objective.id, RunStatus.SUCCEEDED)
    assert OBJECTIVE in model.prompts[0]
    assert audit_actions(db_session, project) == [
        "project.created",
        "objective.created",
        "run.started",
        "run.finished",
        "plan.drafted",
        "approval.requested",
    ]


@pytest.mark.anyio
async def test_starting_planning_twice_plans_once(
    db_session: Session, objective: Objective, background: Background
) -> None:
    model = FakeModel([json.dumps(PLAN)])
    background(model)

    first = await start_planning(objective.id)
    second = await start_planning(objective.id)
    await first.get_result()
    await second.get_result()

    assert model.requests_made == 1
    plans = db_session.scalars(select(Plan).where(Plan.objective_id == objective.id)).all()
    assert len(plans) == 1


@pytest.mark.anyio
async def test_a_plan_that_breaks_the_rules_is_not_saved(
    db_session: Session, objective: Objective, background: Background
) -> None:
    # OTOMFO is not an agent ZIVA can assign in this milestone, and a task may not wait on
    # a later one. The model is asked to correct itself once, then the run fails.
    invalid = {**PLAN, "tasks": [{**PLAN["tasks"][0], "agent": "otomfo", "depends_on": [2]}]}
    background(FakeModel([json.dumps(invalid), json.dumps(invalid)]))

    await plan(objective)

    db_session.refresh(objective)
    assert objective.status == ObjectiveStatus.FAILED
    assert objective.error
    assert db_session.scalars(select(Plan).where(Plan.objective_id == objective.id)).first() is None


@pytest.mark.anyio
async def test_without_a_model_key_planning_fails_with_the_reason(
    db_session: Session, objective: Objective, background: Background
) -> None:
    background(ModelNotConfiguredError("ANTHROPIC_API_KEY is not set in .env."))

    await plan(objective)

    db_session.refresh(objective)
    assert objective.status == ObjectiveStatus.FAILED
    assert objective.error == "ANTHROPIC_API_KEY is not set in .env."


@pytest.mark.anyio
async def test_objectives_saved_before_a_crash_are_planned_at_start_up(
    db_session: Session, objective: Objective, background: Background
) -> None:
    background(FakeModel([json.dumps(PLAN)]))

    await start_unstarted_planning()
    await plan(objective)  # waits for the workflow started above; it does not run again

    db_session.refresh(objective)
    assert objective.status == ObjectiveStatus.AWAITING_APPROVAL


def test_saving_the_same_plan_twice_keeps_one_plan_and_one_approval(
    db_session: Session, objective: Objective
) -> None:
    run = AgentRun(
        project_id=objective.project_id,
        agent="ziva",
        agent_version="test",
        model="claude-opus-5-6",
        status=RunStatus.SUCCEEDED,
        cost_limit_usd=0,
        price_version="test",
        started_at=utcnow(),
        finished_at=utcnow(),
    )
    db_session.add(run)
    db_session.flush()
    draft = PlanDraft.model_validate(PLAN)

    first = save_plan(db_session, objective=objective, draft=draft, run_id=run.id, now=utcnow())
    second = save_plan(db_session, objective=objective, draft=draft, run_id=run.id, now=utcnow())

    assert first.id == second.id
    approvals = db_session.scalars(select(Approval).where(Approval.subject_id == first.id))
    assert len(approvals.all()) == 1


@pytest.mark.anyio
async def test_the_chat_status_shows_only_what_really_happened(
    db_session: Session, project: Project, objective: Objective, background: Background
) -> None:
    assert "ZIVA is drafting the plan." in project_status_text(db_session, project.id)
    background(FakeModel([json.dumps(PLAN)]))

    await plan(objective)

    status = project_status_text(db_session, project.id)
    assert f'"{OBJECTIVE}": plan drafted, waiting for the CEO\'s approval.' in status
    assert "Task 1 (NYANSA): Requirements: proposed" in status


# The API


@pytest.fixture
def started() -> list[uuid.UUID]:
    return []


@pytest.fixture
def api(signed_in: TestClient, started: list[uuid.UUID]) -> Iterator[TestClient]:
    """The signed-in client; starting a workflow is only recorded, so requests stay simple."""

    async def record_start(objective_id: uuid.UUID) -> None:
        started.append(objective_id)

    app.dependency_overrides[get_model] = lambda: FakeModel([])
    app.dependency_overrides[get_planning_starter] = lambda: record_start
    yield signed_in


def test_setting_an_objective_starts_planning(
    api: TestClient, project: Project, started: list[uuid.UUID]
) -> None:
    response = api.post(f"/api/projects/{project.id}/objectives", json={"text": OBJECTIVE})

    assert response.status_code == 202, response.text
    body = response.json()
    assert (body["text"], body["status"], body["plan"]) == (OBJECTIVE, "planning", None)
    assert started == [uuid.UUID(body["id"])]


def test_a_blank_objective_is_refused(api: TestClient, project: Project) -> None:
    response = api.post(f"/api/projects/{project.id}/objectives", json={"text": "   "})

    assert response.status_code == 422


@pytest.mark.anyio
async def test_objectives_are_listed_with_their_plan(
    api: TestClient, project: Project, objective: Objective, background: Background
) -> None:
    background(FakeModel([json.dumps(PLAN)]))
    await plan(objective)

    listed = api.get(f"/api/projects/{project.id}/objectives").json()

    assert len(listed) == 1
    assert listed[0]["status"] == "awaiting_approval"
    assert listed[0]["plan"]["summary"] == PLAN["summary"]
    assert [task["agent"] for task in listed[0]["plan"]["tasks"]] == ["nyansa", "ananse"]
    assert listed[0]["approval"]["status"] == "pending"


def test_objectives_stay_in_their_project(
    api: TestClient, db_session: Session, ceo: Ceo, objective: Objective
) -> None:
    other = create_project(db_session, creator=ceo.user, name="Other", description="")

    assert api.get(f"/api/projects/{other.id}/objectives").json() == []


def test_objectives_need_sign_in(client: TestClient, project: Project) -> None:
    assert client.get(f"/api/projects/{project.id}/objectives").status_code == 401
