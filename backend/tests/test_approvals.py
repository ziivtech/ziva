"""Approvals: only for the exact content shown, once, and within 24 hours."""

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.approvals.models import Approval, ApprovalStatus
from app.approvals.router import get_work_starter
from app.audit.models import AuditEntry
from app.clock import utcnow
from app.main import app
from app.planning.models import Objective, ObjectiveStatus, Plan, Task, TaskStatus
from app.planning.schema import PlanDraft
from app.planning.service import create_objective, project_status_text, save_plan
from app.projects.models import Project
from app.projects.service import create_project
from tests.conftest import Ceo
from tests.test_planning import PLAN


@pytest.fixture(autouse=True)
def no_work_started() -> None:
    """Approving starts the agents' work; that is tested in test_work, not here."""

    async def start_nothing(_objective_id: uuid.UUID) -> None:
        return None

    app.dependency_overrides[get_work_starter] = lambda: start_nothing


@pytest.fixture
def project(db_session: Session, ceo: Ceo) -> Project:
    return create_project(db_session, creator=ceo.user, name="School fees", description="")


@pytest.fixture
def plan(db_session: Session, project: Project, ceo: Ceo) -> Plan:
    """A plan as the planning workflow leaves it: saved, with a pending approval."""
    objective = create_objective(
        db_session, project=project, author=ceo.user, text="Plan reminders", now=utcnow()
    )
    run = AgentRun(
        project_id=project.id,
        objective_id=objective.id,
        agent="ziva",
        agent_version="test",
        model="claude-opus-5-6",
        status=RunStatus.SUCCEEDED,
        cost_limit_usd=Decimal("0.50"),
        cost_usd=Decimal("0.0421"),
        price_version="test",
        started_at=utcnow(),
        finished_at=utcnow(),
    )
    db_session.add(run)
    db_session.flush()
    draft = PlanDraft.model_validate(PLAN)
    return save_plan(db_session, objective=objective, draft=draft, run_id=run.id, now=utcnow())


def approval_for(db: Session, plan: Plan) -> Approval:
    return db.scalars(select(Approval).where(Approval.subject_id == plan.id)).one()


def decide(
    client: TestClient, approval: Approval, decision: str, content_hash: str | None = None
) -> tuple[int, dict[str, object]]:
    url = f"/api/projects/{approval.project_id}/approvals/{approval.id}/decision"
    body = {"decision": decision, "content_hash": content_hash or approval.content_hash}
    response = client.post(url, json=body)
    return response.status_code, response.json()


def task_statuses(db: Session, plan: Plan) -> set[str]:
    return set(db.scalars(select(Task.status).where(Task.plan_id == plan.id)))


def test_approving_a_plan_readies_its_tasks(
    signed_in: TestClient, db_session: Session, plan: Plan, ceo: Ceo
) -> None:
    approval = approval_for(db_session, plan)

    code, body = decide(signed_in, approval, "approve")

    assert code == 200, body
    assert body["status"] == "approved"
    db_session.refresh(approval)
    assert approval.decided_by == ceo.user.id
    assert approval.decided_at is not None
    objective = db_session.get_one(Objective, plan.objective_id)
    assert objective.status == ObjectiveStatus.APPROVED
    assert task_statuses(db_session, plan) == {TaskStatus.WAITING}
    actions = db_session.scalars(select(AuditEntry.action).order_by(AuditEntry.id)).all()
    assert actions[-1] == "approval.approved"


def test_rejecting_a_plan_cancels_its_tasks(
    signed_in: TestClient, db_session: Session, plan: Plan
) -> None:
    code, body = decide(signed_in, approval_for(db_session, plan), "reject")

    assert (code, body["status"]) == (200, "rejected")
    assert db_session.get_one(Objective, plan.objective_id).status == ObjectiveStatus.REJECTED
    assert task_statuses(db_session, plan) == {TaskStatus.CANCELLED}


def test_an_approval_works_only_once(
    signed_in: TestClient, db_session: Session, plan: Plan
) -> None:
    approval = approval_for(db_session, plan)
    decide(signed_in, approval, "approve")

    code, body = decide(signed_in, approval, "reject")

    assert (code, body["detail"]) == (409, "This was already approved.")
    assert db_session.get_one(Objective, plan.objective_id).status == ObjectiveStatus.APPROVED


def test_an_approval_applies_only_to_the_content_shown(
    signed_in: TestClient, db_session: Session, plan: Plan
) -> None:
    approval = approval_for(db_session, plan)

    code, body = decide(signed_in, approval, "approve", content_hash="0" * 64)

    assert code == 409
    assert "not what is waiting" in str(body["detail"])
    db_session.refresh(approval)
    assert approval.status == ApprovalStatus.PENDING


def test_an_approval_expires_after_24_hours(
    signed_in: TestClient, db_session: Session, plan: Plan
) -> None:
    approval = approval_for(db_session, plan)
    approval.expires_at = utcnow() - timedelta(seconds=1)
    db_session.flush()

    code, body = decide(signed_in, approval, "approve")

    assert code == 409
    assert "expired" in str(body["detail"])
    db_session.refresh(approval)
    assert approval.status == ApprovalStatus.EXPIRED
    assert db_session.get_one(Objective, plan.objective_id).status == ObjectiveStatus.EXPIRED
    assert task_statuses(db_session, plan) == {TaskStatus.CANCELLED}
    assert "has expired" in project_status_text(db_session, plan.project_id)


def test_overdue_approvals_are_shown_as_expired(
    signed_in: TestClient, db_session: Session, plan: Plan
) -> None:
    approval = approval_for(db_session, plan)
    approval.expires_at = utcnow() - timedelta(minutes=5)
    db_session.flush()

    listed = signed_in.get("/api/approvals").json()

    assert [(item["id"], item["status"]) for item in listed] == [(str(approval.id), "expired")]
    entry = db_session.scalars(
        select(AuditEntry).where(AuditEntry.action == "approval.expired")
    ).one()
    assert entry.subject_id == str(approval.id)


def test_the_approvals_page_lists_waiting_plans_with_their_project(
    signed_in: TestClient, db_session: Session, plan: Plan, project: Project
) -> None:
    listed = signed_in.get("/api/approvals").json()

    assert len(listed) == 1
    item = listed[0]
    assert item["status"] == "pending"
    assert item["project"] == {"id": str(project.id), "name": "School fees"}
    assert item["content_hash"] == plan.content_hash
    assert item["objective"]["plan"]["summary"] == PLAN["summary"]
    assert item["objective"]["plan"]["cost_usd"] == "0.042100"


def test_a_decision_must_name_the_right_project(
    signed_in: TestClient, db_session: Session, plan: Plan, ceo: Ceo
) -> None:
    other = create_project(db_session, creator=ceo.user, name="Other", description="")
    approval = approval_for(db_session, plan)
    url = f"/api/projects/{other.id}/approvals/{approval.id}/decision"

    response = signed_in.post(url, json={"decision": "approve", "content_hash": plan.content_hash})

    assert response.status_code == 404
    db_session.refresh(approval)
    assert approval.status == ApprovalStatus.PENDING


def test_approvals_need_sign_in(client: TestClient) -> None:
    assert client.get("/api/approvals").status_code == 401
