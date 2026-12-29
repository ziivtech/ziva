"""The command centre, the activity page and the audit log show only what really happened."""

from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.clock import utcnow
from app.projects.models import Project
from app.projects.service import create_project
from tests.conftest import Ceo


@pytest.fixture
def project(db_session: Session, ceo: Ceo) -> Project:
    return create_project(db_session, creator=ceo.user, name="School fees", description="")


def add_run(
    db: Session,
    project: Project,
    *,
    agent: str = "nyansa",
    status: RunStatus = RunStatus.SUCCEEDED,
    cost: str = "0.10",
    minutes_ago: float = 1,
    result: str = "A document.",
) -> AgentRun:
    started = utcnow() - timedelta(minutes=minutes_ago)
    run = AgentRun(
        project_id=project.id,
        agent=agent,
        agent_version="1+rules1@test",
        model="claude-opus-5-6",
        status=status,
        cost_limit_usd=Decimal("0.50"),
        cost_usd=Decimal(cost),
        price_version="test",
        requests=2,
        input_tokens=1_000,
        output_tokens=400,
        result=None if status == RunStatus.RUNNING else result,
        started_at=started,
        finished_at=None if status == RunStatus.RUNNING else started + timedelta(seconds=30),
    )
    db.add(run)
    db.flush()
    return run


def test_a_quiet_command_centre_shows_every_agent_idle(signed_in: TestClient) -> None:
    body = signed_in.get("/api/overview").json()

    assert [agent["agent"] for agent in body["agents"]] == [
        "ziva",
        "nyansa",
        "ananse",
        "sika",
        "dawuro",
        "okyeame",
    ]
    assert all(agent["working_on"] is None for agent in body["agents"])
    assert body["spend"] == {"today_usd": "0", "month_usd": "0", "month_limit_usd": "30.00"}
    assert body["waiting"] == {"count": 0, "items": []}
    assert body["documents"] == []


def test_the_command_centre_shows_who_is_working_and_what_was_spent(
    signed_in: TestClient, db_session: Session, project: Project
) -> None:
    add_run(db_session, project, agent="ananse", status=RunStatus.RUNNING, cost="0.02")
    # Started longer ago than any run may last: it was cut off, so it is not shown as working.
    add_run(db_session, project, agent="sika", status=RunStatus.RUNNING, minutes_ago=30)
    add_run(db_session, project, agent="nyansa", cost="0.25")

    body = signed_in.get("/api/overview").json()

    agents = {agent["agent"]: agent for agent in body["agents"]}
    assert agents["ananse"]["working_on"]["project"]["name"] == "School fees"
    assert agents["ananse"]["working_on"]["doing"] == "Replying in chat"
    assert agents["sika"]["working_on"] is None
    assert agents["nyansa"]["working_on"] is None
    assert Decimal(agents["nyansa"]["month_usd"]) == Decimal("0.25")
    # Every run counts towards spend, the cut-off one too: 0.02 + 0.10 + 0.25.
    assert Decimal(body["spend"]["today_usd"]) == Decimal("0.37")


def test_the_activity_page_lists_runs_newest_first_with_tokens_and_cost(
    signed_in: TestClient, db_session: Session, project: Project
) -> None:
    older = add_run(db_session, project, agent="nyansa", minutes_ago=10, result="x" * 1_000)
    newer = add_run(db_session, project, agent="ananse", minutes_ago=2)

    runs = signed_in.get("/api/activity").json()

    assert [run["id"] for run in runs] == [str(newer.id), str(older.id)]
    first = runs[1]
    assert (first["agent"], first["status"], first["input_tokens"], first["output_tokens"]) == (
        "nyansa",
        "succeeded",
        1_000,
        400,
    )
    assert first["cost_usd"] == "0.100000"
    assert len(first["result"]) == 280
    assert first["result_is_cut"] is True
    detail = signed_in.get(f"/api/activity/{older.id}").json()
    assert len(detail["result"]) == 1_000


def test_the_activity_page_pages_and_filters_by_project(
    signed_in: TestClient, db_session: Session, project: Project, ceo: Ceo
) -> None:
    other = create_project(db_session, creator=ceo.user, name="Other", description="")
    mine = add_run(db_session, project, minutes_ago=5)
    add_run(db_session, other, minutes_ago=3)
    newest = add_run(db_session, project, minutes_ago=1)

    only_mine = signed_in.get(f"/api/activity?project_id={project.id}").json()
    next_page = signed_in.get(
        "/api/activity", params={"before": newest.started_at.isoformat(), "limit": 1}
    ).json()

    assert [run["id"] for run in only_mine] == [str(newest.id), str(mine.id)]
    assert [run["project"]["name"] for run in next_page] == ["Other"]


def test_an_unknown_run_is_not_found(signed_in: TestClient) -> None:
    response = signed_in.get("/api/activity/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404


def test_the_audit_log_page_lists_entries_newest_first(
    signed_in: TestClient, project: Project, ceo: Ceo
) -> None:
    entries = signed_in.get("/api/audit").json()

    actions = [entry["action"] for entry in entries]
    assert actions[:2] == ["project.created", "auth.login_succeeded"]
    project_entries = signed_in.get(f"/api/audit?project_id={project.id}").json()
    assert [entry["action"] for entry in project_entries] == ["project.created"]
    assert project_entries[0]["project"] == {"id": str(project.id), "name": "School fees"}
    assert len(project_entries[0]["hash"]) == 64
    earlier = signed_in.get(f"/api/audit?before_id={entries[0]['id']}").json()
    assert all(entry["id"] < entries[0]["id"] for entry in earlier)


def test_these_pages_need_sign_in(client: TestClient) -> None:
    for path in ("/api/overview", "/api/activity", "/api/audit"):
        assert client.get(path).status_code == 401
