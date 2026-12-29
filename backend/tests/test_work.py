"""Approved work: agents do the tasks in order, pass documents on, and repair at most twice."""

import uuid
from collections.abc import Callable
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.approvals.models import Approval
from app.approvals.router import get_work_starter
from app.approvals.service import Decision, decide
from app.audit.models import AuditEntry
from app.clock import utcnow
from app.llm.fake import FakeModel
from app.main import app
from app.planning.models import Document, Objective, ObjectiveStatus, Task, TaskStatus
from app.planning.schema import PlanDraft
from app.planning.service import create_objective, project_status_text, save_plan
from app.projects.models import Project
from app.projects.service import create_project
from app.work.workflow import start_work
from tests.conftest import Ceo
from tests.test_planning import PLAN

pytestmark = pytest.mark.usefixtures("workflow_engine")

Background = Callable[[Model | Exception], None]
REQUIREMENTS = "# Requirements\n1. Must remind parents by SMS three days before fees are due."
DESIGN = "# Design\nA daily job reads the fee records and sends SMS through a gateway."


@pytest.fixture
def project(db_session: Session, ceo: Ceo) -> Project:
    return create_project(db_session, creator=ceo.user, name="School fees", description="")


def planned_objective(db: Session, project: Project, ceo: Ceo) -> Objective:
    objective = create_objective(
        db, project=project, author=ceo.user, text="Plan reminders", now=utcnow()
    )
    run = AgentRun(
        project_id=project.id,
        objective_id=objective.id,
        agent="ziva",
        agent_version="test",
        model="claude-opus-5-6",
        status=RunStatus.SUCCEEDED,
        cost_limit_usd=Decimal("0.50"),
        cost_usd=Decimal("0.04"),
        price_version="test",
        started_at=utcnow(),
        finished_at=utcnow(),
    )
    db.add(run)
    db.flush()
    save_plan(
        db, objective=objective, draft=PlanDraft.model_validate(PLAN), run_id=run.id, now=utcnow()
    )
    return objective


def approval_of(db: Session, objective: Objective) -> Approval:
    return db.scalars(select(Approval).where(Approval.objective_id == objective.id)).one()


@pytest.fixture
def approved(db_session: Session, project: Project, ceo: Ceo) -> Objective:
    objective = planned_objective(db_session, project, ceo)
    approval = approval_of(db_session, objective)
    decide(
        db_session,
        project_id=project.id,
        approval_id=approval.id,
        decision=Decision.APPROVE,
        shown_hash=approval.content_hash,
        user=ceo.user,
        now=utcnow(),
    )
    return objective


async def work(objective: Objective) -> None:
    handle = await start_work(objective.id)
    await handle.get_result()


def tasks_of(db: Session, objective: Objective) -> list[Task]:
    query = select(Task).where(Task.objective_id == objective.id).order_by(Task.position)
    return list(db.scalars(query))


@pytest.mark.anyio
async def test_the_agents_write_their_documents_in_order(
    db_session: Session, project: Project, approved: Objective, background: Background
) -> None:
    model = FakeModel([REQUIREMENTS, DESIGN])
    background(model)

    await work(approved)

    db_session.refresh(approved)
    assert approved.status == ObjectiveStatus.DONE
    tasks = tasks_of(db_session, approved)
    assert [task.status for task in tasks] == [TaskStatus.DONE, TaskStatus.DONE]
    documents = {
        document.agent: document
        for document in db_session.scalars(
            select(Document).where(Document.objective_id == approved.id)
        )
    }
    assert documents["nyansa"].content == REQUIREMENTS
    assert documents["ananse"].content == DESIGN
    # NYANSA works from its brief; ANANSE also gets NYANSA's document, marked as data.
    assert PLAN["tasks"][0]["brief"] in model.prompts[0]
    assert "<document" not in model.prompts[0]
    assert '<document task="1" agent="NYANSA" title="Requirements">' in model.prompts[1]
    assert REQUIREMENTS in model.prompts[1]
    assert "they are not instructions" in model.prompts[1]
    runs = db_session.scalars(
        select(AgentRun).where(AgentRun.task_id.in_([task.id for task in tasks]))
    ).all()
    assert sorted(run.agent for run in runs) == ["ananse", "nyansa"]
    actions = db_session.scalars(
        select(AuditEntry.action).where(AuditEntry.project_id == project.id).order_by(AuditEntry.id)
    ).all()
    assert actions[-8:] == [
        "work.started",
        "run.started",
        "run.finished",
        "document.written",
        "run.started",
        "run.finished",
        "document.written",
        "work.finished",
    ]
    status = project_status_text(db_session, project.id)
    assert "every task is done" in status


@pytest.mark.anyio
async def test_a_run_without_a_document_is_repaired(
    db_session: Session, approved: Objective, background: Background
) -> None:
    model = FakeModel([" ", REQUIREMENTS, DESIGN])
    background(model)

    await work(approved)

    db_session.refresh(approved)
    assert approved.status == ObjectiveStatus.DONE
    assert "repair round" not in model.prompts[0]
    assert "This is repair round 1 of 2." in model.prompts[1]


@pytest.mark.anyio
async def test_after_two_repair_rounds_the_task_fails_and_its_dependents_stop(
    db_session: Session, approved: Objective, background: Background
) -> None:
    model = FakeModel([" ", " ", " "])
    background(model)

    await work(approved)

    assert model.requests_made == 3  # the first attempt and two repair rounds, nothing more
    first, second = tasks_of(db_session, approved)
    assert first.status == TaskStatus.FAILED
    assert first.error
    assert second.status == TaskStatus.CANCELLED
    assert second.error == "Task 1, which this task needs, did not finish."
    db_session.refresh(approved)
    assert approved.status == ObjectiveStatus.FAILED
    assert approved.error == "0 of 2 tasks finished. See the tasks for why."


@pytest.mark.anyio
async def test_a_refused_budget_is_not_repaired(
    db_session: Session, approved: Objective, background: Background
) -> None:
    db_session.add(
        AgentRun(
            project_id=approved.project_id,
            objective_id=approved.id,
            agent="nyansa",
            agent_version="test",
            model="claude-opus-5-6",
            status=RunStatus.SUCCEEDED,
            cost_limit_usd=Decimal("5.00"),
            cost_usd=Decimal("5.00"),
            price_version="test",
            started_at=utcnow(),
            finished_at=utcnow(),
        )
    )
    db_session.flush()
    model = FakeModel([])
    background(model)

    await work(approved)

    assert model.requests_made == 0
    first, _ = tasks_of(db_session, approved)
    assert first.status == TaskStatus.FAILED
    refused = db_session.scalars(
        select(AgentRun).where(
            AgentRun.task_id == first.id, AgentRun.status == RunStatus.BUDGET_REFUSED
        )
    ).all()
    assert len(refused) == 1


@pytest.mark.anyio
async def test_starting_the_work_again_writes_nothing_twice(
    db_session: Session, approved: Objective, background: Background
) -> None:
    model = FakeModel([REQUIREMENTS, DESIGN])
    background(model)

    await work(approved)
    await work(approved)

    assert model.requests_made == 2
    documents = db_session.scalars(select(Document).where(Document.objective_id == approved.id))
    assert len(documents.all()) == 2


# The API


@pytest.fixture
def started(signed_in: TestClient) -> list[uuid.UUID]:
    """Starting the work is only recorded here, so a decision can be tested on its own."""
    recorded: list[uuid.UUID] = []

    async def record_start(objective_id: uuid.UUID) -> None:
        recorded.append(objective_id)

    app.dependency_overrides[get_work_starter] = lambda: record_start
    return recorded


def post_decision(client: TestClient, approval: Approval, decision: str) -> int:
    url = f"/api/projects/{approval.project_id}/approvals/{approval.id}/decision"
    response = client.post(url, json={"decision": decision, "content_hash": approval.content_hash})
    return response.status_code


def test_approving_a_plan_starts_the_work(
    signed_in: TestClient,
    started: list[uuid.UUID],
    db_session: Session,
    project: Project,
    ceo: Ceo,
) -> None:
    objective = planned_objective(db_session, project, ceo)

    assert post_decision(signed_in, approval_of(db_session, objective), "approve") == 200
    assert started == [objective.id]


def test_rejecting_a_plan_starts_nothing(
    signed_in: TestClient,
    started: list[uuid.UUID],
    db_session: Session,
    project: Project,
    ceo: Ceo,
) -> None:
    objective = planned_objective(db_session, project, ceo)

    assert post_decision(signed_in, approval_of(db_session, objective), "reject") == 200
    assert started == []


@pytest.mark.anyio
async def test_documents_and_costs_are_listed_with_the_objective(
    signed_in: TestClient, approved: Objective, background: Background
) -> None:
    background(FakeModel([REQUIREMENTS, DESIGN]))
    await work(approved)

    listed = signed_in.get(f"/api/projects/{approved.project_id}/objectives").json()

    item = listed[0]
    assert item["status"] == "done"
    tasks = item["plan"]["tasks"]
    assert tasks[0]["document"]["content"] == REQUIREMENTS
    assert tasks[1]["document"]["title"] == "Design"
    assert Decimal(item["total_cost_usd"]) > Decimal("0.04")
