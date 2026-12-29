import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import AuditEntry


def create(client: TestClient, name: str, description: str = "") -> dict[str, str]:
    response = client.post("/api/projects", json={"name": name, "description": description})
    assert response.status_code == 201, response.text
    created: dict[str, str] = response.json()
    return created


def test_projects_require_sign_in(client: TestClient) -> None:
    assert client.get("/api/projects").status_code == 401
    assert client.post("/api/projects", json={"name": "Fees"}).status_code == 401
    assert client.get(f"/api/projects/{uuid.uuid4()}").status_code == 401


def test_create_and_list_projects_newest_first(signed_in: TestClient) -> None:
    assert signed_in.get("/api/projects").json() == []

    first = create(signed_in, "  School fees reminders  ", "Remind parents before fees are due.")
    second = create(signed_in, "Staff portal")

    assert first["name"] == "School fees reminders"  # surrounding spaces removed
    listed = signed_in.get("/api/projects").json()
    assert [project["id"] for project in listed] == [second["id"], first["id"]]


def test_creating_a_project_is_audited_under_that_project(
    signed_in: TestClient, db_session: Session
) -> None:
    project = create(signed_in, "School fees reminders")

    entry = db_session.scalars(
        select(AuditEntry).where(AuditEntry.action == "project.created")
    ).one()
    assert str(entry.project_id) == project["id"]
    assert entry.details == {"name": "School fees reminders"}


def test_project_names_are_unique_ignoring_case(signed_in: TestClient) -> None:
    create(signed_in, "School fees reminders")

    response = signed_in.post("/api/projects", json={"name": "SCHOOL FEES REMINDERS"})

    assert response.status_code == 409
    assert response.json() == {"detail": "A project with this name already exists."}


def test_invalid_project_details_are_rejected(signed_in: TestClient) -> None:
    for body in ({"name": "   "}, {"name": "x" * 121}, {"name": "ok", "description": "x" * 2001}):
        assert signed_in.post("/api/projects", json=body).status_code == 422


def test_open_one_project(signed_in: TestClient) -> None:
    project = create(signed_in, "School fees reminders")

    assert signed_in.get(f"/api/projects/{project['id']}").json() == project
    assert signed_in.get(f"/api/projects/{uuid.uuid4()}").status_code == 404
    assert signed_in.get("/api/projects/not-a-uuid").status_code == 422
