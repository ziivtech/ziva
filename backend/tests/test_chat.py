"""Chat with ZIVA: messages are saved, replies stream in pieces, and every reply is a run."""

import json
from collections.abc import Iterator
from contextlib import nullcontext
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.audit.models import AuditEntry
from app.chat.models import ChatMessage, Speaker
from app.chat.service import prompt_for
from app.clock import utcnow
from app.config import get_settings
from app.db import get_session_factory
from app.llm import dependencies as model_dependencies
from app.llm.dependencies import get_model
from app.llm.fake import FakeModel
from app.main import app
from app.projects.models import Project
from app.projects.service import create_project
from tests.conftest import Ceo


@pytest.fixture
def project(db_session: Session, ceo: Ceo) -> Project:
    return create_project(db_session, creator=ceo.user, name="School fees", description="")


@pytest.fixture
def model() -> FakeModel:
    return FakeModel(["Happy to help. What should the reminders say?", "Second reply."])


@pytest.fixture
def chat(signed_in: TestClient, db_session: Session, model: FakeModel) -> Iterator[TestClient]:
    """The signed-in client, with ZIVA on the fake model and replies saved in the test session."""
    app.dependency_overrides[get_model] = lambda: model
    app.dependency_overrides[get_session_factory] = lambda: lambda: nullcontext(db_session)
    yield signed_in


def send(client: TestClient, project: Project, text: str) -> list[dict[str, Any]]:
    url = f"/api/projects/{project.id}/chat/messages"
    with client.stream("POST", url, json={"text": text}) as response:
        assert response.status_code == 200, response.read()
        assert response.headers["content-type"].startswith("application/x-ndjson")
        return [json.loads(line) for line in response.iter_lines() if line]


def test_a_reply_streams_in_pieces_and_is_saved(
    chat: TestClient, project: Project, db_session: Session
) -> None:
    events = send(chat, project, "Plan a school fees reminder feature")

    first, *middle, last = events
    assert first["type"] == "message"
    assert first["message"]["role"] == "ceo"
    pieces = [event["text"] for event in middle if event["type"] == "text"]
    assert len(pieces) > 1
    assert "".join(pieces) == "Happy to help. What should the reminders say?"
    assert last["type"] == "done"
    assert last["message"]["content"] == "Happy to help. What should the reminders say?"
    assert last["message"]["error"] is None

    saved = chat.get(f"/api/projects/{project.id}/chat/messages").json()
    assert [(m["role"], m["content"]) for m in saved] == [
        ("ceo", "Plan a school fees reminder feature"),
        ("ziva", "Happy to help. What should the reminders say?"),
    ]


def test_each_reply_is_a_recorded_run_of_ziva(
    chat: TestClient, project: Project, db_session: Session
) -> None:
    events = send(chat, project, "Hello")

    run = db_session.get_one(AgentRun, events[-1]["message"]["run_id"])
    assert (run.agent, run.status, run.project_id) == ("ziva", RunStatus.SUCCEEDED, project.id)
    assert run.agent_version.startswith("2+rules1@")
    assert run.cost_usd > 0
    assert Decimal(events[-1]["message"]["cost_usd"]) == run.cost_usd


def test_sending_a_message_is_audited(
    chat: TestClient, project: Project, db_session: Session
) -> None:
    events = send(chat, project, "Hello")

    action = db_session.scalar(
        select(AuditEntry.action).where(AuditEntry.subject_id == events[0]["message"]["id"])
    )
    assert action == "chat.message_sent"


def test_ziva_sees_the_project_and_the_conversation_so_far(
    chat: TestClient, project: Project, model: FakeModel
) -> None:
    send(chat, project, "Plan a school fees reminder feature")
    send(chat, project, "Use SMS")

    latest = model.prompts[-1]
    assert "Project: School fees" in latest
    assert "CEO: Plan a school fees reminder feature" in latest
    assert "ZIVA: Happy to help." in latest
    assert "No objectives have been set in this project yet." in latest
    assert latest.endswith("The CEO's new message:\nUse SMS")


def test_the_conversation_is_trimmed_and_failed_replies_are_left_out(project: Project) -> None:
    earlier = [
        ChatMessage(project_id=project.id, role=Speaker.CEO, content="old " * 4_000),
        ChatMessage(project_id=project.id, role=Speaker.ZIVA, content="", error="Failed."),
        ChatMessage(project_id=project.id, role=Speaker.CEO, content="Recent question"),
    ]

    prompt = prompt_for(project, "No objectives.", earlier, "New question")

    assert "CEO: Recent question" in prompt
    assert "old old" not in prompt
    assert "Failed." not in prompt


def test_a_reply_refused_for_budget_is_saved_with_the_reason(
    chat: TestClient, project: Project, db_session: Session, model: FakeModel
) -> None:
    db_session.add(
        AgentRun(
            project_id=project.id,
            agent="ananse",
            agent_version="test",
            model="claude-opus-5-6",
            status=RunStatus.SUCCEEDED,
            cost_limit_usd=Decimal("30"),
            cost_usd=Decimal("30"),
            price_version="test",
            finished_at=utcnow(),
        )
    )
    db_session.flush()

    events = send(chat, project, "Hello")

    done = events[-1]
    assert done["type"] == "done"
    assert done["message"]["error"] == "No month budget left."
    assert model.requests_made == 0


def test_one_reply_at_a_time_per_project(
    chat: TestClient, project: Project, db_session: Session
) -> None:
    db_session.add(
        AgentRun(
            project_id=project.id,
            agent="ziva",
            agent_version="test",
            model="claude-opus-5-6",
            status=RunStatus.RUNNING,
            cost_limit_usd=Decimal("0.50"),
            price_version="test",
        )
    )
    db_session.flush()

    response = chat.post(f"/api/projects/{project.id}/chat/messages", json={"text": "Hello?"})

    assert response.status_code == 409


def test_without_a_key_chat_says_so_and_saves_nothing(
    signed_in: TestClient, project: Project, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    no_key = get_settings().model_copy(update={"anthropic_api_key": None})
    monkeypatch.setattr(model_dependencies, "get_settings", lambda: no_key)

    response = signed_in.post(f"/api/projects/{project.id}/chat/messages", json={"text": "Hi"})

    assert response.status_code == 503
    assert "ANTHROPIC_API_KEY" in response.json()["detail"]
    assert db_session.scalars(select(ChatMessage)).all() == []


def test_a_blank_message_is_rejected(chat: TestClient, project: Project) -> None:
    response = chat.post(f"/api/projects/{project.id}/chat/messages", json={"text": "   "})

    assert response.status_code == 422


def test_messages_belong_to_their_project(
    chat: TestClient, project: Project, db_session: Session, ceo: Ceo
) -> None:
    other = create_project(db_session, creator=ceo.user, name="Other project", description="")
    send(chat, project, "Only for school fees")

    assert chat.get(f"/api/projects/{other.id}/chat/messages").json() == []


def test_chat_needs_sign_in(client: TestClient, project: Project) -> None:
    response = client.get(f"/api/projects/{project.id}/chat/messages")

    assert response.status_code == 401
