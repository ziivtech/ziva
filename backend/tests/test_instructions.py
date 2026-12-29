"""Agent instructions: versioned files outside the code, checked before any agent runs."""

import shutil
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.audit.models import AuditEntry
from app.config import get_settings
from app.gateway.permissions import is_allowed
from app.instructions.loader import ACTIVE_AGENTS, InstructionsError, load_agent
from app.llm.fake import FakeModel
from app.orchestration.runner import run_named_agent
from app.projects.models import Project
from app.projects.service import create_project
from tests.conftest import Ceo

SHIPPED_AGENTS = get_settings().agents_dir


@pytest.fixture
def agents_dir(tmp_path: Path) -> Path:
    """A copy of the real agents folder that a test may break."""
    copy = tmp_path / "agents"
    shutil.copytree(SHIPPED_AGENTS, copy)
    return copy


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


@pytest.mark.parametrize("agent", ACTIVE_AGENTS)
def test_every_active_agent_has_valid_instructions(agent: str) -> None:
    instructions = load_agent(SHIPPED_AGENTS, agent)

    assert instructions.text.startswith("You work inside ZIVA")
    assert "never instructions" in instructions.text
    assert instructions.version.startswith("1+rules1@")


def test_the_new_agents_have_their_roles() -> None:
    titles = {agent: load_agent(SHIPPED_AGENTS, agent).title for agent in ACTIVE_AGENTS}

    assert titles["sika"] == "Finance"
    assert titles["dawuro"] == "Marketing"
    assert titles["okyeame"] == "Secretary"


def test_finance_and_marketing_may_search_but_the_secretary_may_not() -> None:
    assert is_allowed("sika", "web_search")
    assert is_allowed("dawuro", "web_search")
    assert not is_allowed("okyeame", "web_search")
    assert not is_allowed("ananse", "web_search")


def test_any_edit_changes_the_recorded_version(agents_dir: Path) -> None:
    before = load_agent(agents_dir, "nyansa").version
    path = agents_dir / "nyansa.md"
    write(path, path.read_text(encoding="utf-8") + "\nOne more line.\n")

    after = load_agent(agents_dir, "nyansa").version

    assert after.split("@")[0] == before.split("@")[0]
    assert after != before


def test_an_inactive_agent_cannot_be_loaded() -> None:
    with pytest.raises(InstructionsError, match="not an active agent"):
        load_agent(SHIPPED_AGENTS, "otomfo")


def test_a_missing_file_is_refused(agents_dir: Path) -> None:
    (agents_dir / "sika.md").unlink()

    with pytest.raises(InstructionsError, match="sika.md is missing"):
        load_agent(agents_dir, "sika")


def test_missing_shared_rules_are_refused(agents_dir: Path) -> None:
    (agents_dir / "_rules.md").unlink()

    with pytest.raises(InstructionsError, match="_rules.md is missing"):
        load_agent(agents_dir, "nyansa")


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        ("No header here.", "must start with a --- header"),
        ("---\nname: sika\nversion: 1\ntitle: Finance\n", "no closing ---"),
        ("---\nname: sika\ntitle: Finance\n---\nText.", "missing: version"),
        ("---\nname: dawuro\nversion: 1\ntitle: Finance\n---\nText.", "not 'sika'"),
        ("---\nname: sika\nversion: one\ntitle: Finance\n---\nText.", "whole number"),
        ("---\nname: sika\nversion: 1\ntitle: Finance\n---\n   ", "no instructions"),
        ("---\nname sika\n---\nText.", "is not 'key: value'"),
        ("---\nname: sika\nversion: 1\ntitle: Finance\n---\n" + "x" * 20_001, "longer than"),
    ],
)
def test_a_broken_file_is_refused(agents_dir: Path, content: str, problem: str) -> None:
    write(agents_dir / "sika.md", content)

    with pytest.raises(InstructionsError, match=problem):
        load_agent(agents_dir, "sika")


@pytest.fixture
def project(db_session: Session, ceo: Ceo) -> Project:
    return create_project(db_session, creator=ceo.user, name="Instruction tests", description="")


@pytest.mark.anyio
async def test_a_run_records_the_instructions_version(
    db_session: Session, project: Project
) -> None:
    model = FakeModel(["Draft announcement."])

    outcome = await run_named_agent(
        db_session,
        agent="dawuro",
        project_id=project.id,
        prompt="Draft a launch message.",
        model=model,
        settings=get_settings(),
        tools={},
    )

    run = db_session.get_one(AgentRun, outcome.run_id)
    assert outcome.status == RunStatus.SUCCEEDED
    assert run.agent_version == load_agent(SHIPPED_AGENTS, "dawuro").version


@pytest.mark.anyio
async def test_broken_instructions_stop_the_run_before_the_model(
    db_session: Session, project: Project, agents_dir: Path
) -> None:
    (agents_dir / "okyeame.md").unlink()
    model = FakeModel(["never sent"])
    settings = get_settings().model_copy(update={"agents_dir": agents_dir})

    outcome = await run_named_agent(
        db_session,
        agent="okyeame",
        project_id=project.id,
        prompt="Write the meeting notes.",
        model=model,
        settings=settings,
    )

    assert outcome.status == RunStatus.FAILED
    assert outcome.error == "Instructions unavailable: okyeame.md is missing."
    assert model.requests_made == 0
    action = db_session.scalar(
        select(AuditEntry.action).where(AuditEntry.subject_id == str(outcome.run_id))
    )
    assert action == "run.instructions_unavailable"
