"""Agent runs: limits on money, steps and time are enforced in code, and every run is recorded."""

import asyncio
import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from pydantic import SecretStr
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.audit.models import AuditEntry
from app.clock import utcnow
from app.config import Settings, get_settings
from app.llm.adapter import ModelNotConfiguredError, build_model
from app.llm.fake import FakeModel
from app.orchestration.runner import RunOutcome, RunRequest, run_agent
from app.projects.models import Project
from app.projects.service import create_project
from tests.conftest import Ceo

pytestmark = pytest.mark.anyio


@pytest.fixture
def project(db_session: Session, ceo: Ceo) -> Project:
    return create_project(db_session, creator=ceo.user, name="School fees", description="")


def settings_with(**changes: Any) -> Settings:
    return get_settings().model_copy(update=changes)


def request_for(project: Project, **changes: Any) -> RunRequest:
    fields: dict[str, Any] = {
        "project_id": project.id,
        "agent": "nyansa",
        "agent_version": "test-1",
        "instructions": "Write requirements.",
        "prompt": "Plan a school fees reminder feature.",
    }
    return RunRequest(**(fields | changes))


def add_past_run(db: Session, project: Project, cost: str, **fields: Any) -> AgentRun:
    run = AgentRun(
        project_id=project.id,
        agent="ananse",
        agent_version="test-1",
        model="claude-opus-5-6",
        status=fields.pop("status", RunStatus.SUCCEEDED),
        cost_limit_usd=Decimal(fields.pop("cost_limit", cost)),
        cost_usd=Decimal(cost),
        price_version="test",
        started_at=fields.pop("started_at", utcnow()),
        finished_at=fields.pop("finished_at", utcnow()),
        **fields,
    )
    db.add(run)
    db.flush()
    return run


async def start_run(
    db: Session, project: Project, model: Model, settings: Settings | None = None, **changes: Any
) -> RunOutcome:
    return await run_agent(
        db, request_for(project, **changes), model=model, settings=settings or get_settings()
    )


def audit_actions(db: Session, run_id: uuid.UUID) -> list[str]:
    entries = db.scalars(
        select(AuditEntry).where(AuditEntry.subject_id == str(run_id)).order_by(AuditEntry.id)
    )
    return [entry.action for entry in entries]


async def test_a_run_records_its_tokens_exact_cost_and_result(
    db_session: Session, project: Project
) -> None:
    reply = "Requirements: remind parents by SMS."
    model = FakeModel([reply], input_tokens=1_000, output_tokens=200)

    outcome = await start_run(db_session, project, model)

    run = db_session.get_one(AgentRun, outcome.run_id)
    assert outcome.status == RunStatus.SUCCEEDED
    assert outcome.output == reply
    assert (run.requests, run.input_tokens, run.output_tokens) == (1, 1_000, 200)
    # 1,000 x $4 + 200 x $20, per million tokens
    assert run.cost_usd == Decimal("0.008")
    assert run.finished_at is not None
    assert audit_actions(db_session, run.id) == ["run.started", "run.finished"]


async def test_no_budget_left_means_the_model_is_never_called(
    db_session: Session, project: Project
) -> None:
    add_past_run(db_session, project, cost="30.00")
    model = FakeModel(["never sent"])

    outcome = await start_run(db_session, project, model)

    assert outcome.status == RunStatus.BUDGET_REFUSED
    assert outcome.error == "No month budget left."
    assert model.requests_made == 0
    assert audit_actions(db_session, outcome.run_id) == ["run.budget_refused"]


async def test_repair_rounds_share_the_task_budget(db_session: Session, project: Project) -> None:
    task_id = uuid.uuid4()
    add_past_run(db_session, project, cost="0.49", task_id=task_id)
    model = FakeModel(["never sent"])

    outcome = await start_run(db_session, project, model, task_id=task_id)

    assert outcome.status == RunStatus.BUDGET_REFUSED
    assert outcome.error == "No task budget left."
    assert model.requests_made == 0


async def test_the_objective_budget_applies_across_its_tasks(
    db_session: Session, project: Project
) -> None:
    objective_id = uuid.uuid4()
    add_past_run(db_session, project, cost="5.00", objective_id=objective_id)
    model = FakeModel(["never sent"])

    outcome = await start_run(
        db_session, project, model, objective_id=objective_id, task_id=uuid.uuid4()
    )

    assert outcome.error == "No objective budget left."
    assert model.requests_made == 0


async def test_max_tokens_is_cut_to_what_the_money_left_can_pay_for(
    db_session: Session, project: Project
) -> None:
    add_past_run(db_session, project, cost="29.90")
    model = FakeModel(["short answer"])

    await start_run(db_session, project, model)

    # $0.10 left buys at most 5,000 output tokens at $20 per million, less the input estimate.
    [max_tokens] = model.max_tokens_seen
    assert max_tokens is not None
    assert 1_024 <= max_tokens < 5_000


async def test_a_run_in_progress_holds_its_full_limit(
    db_session: Session, project: Project
) -> None:
    add_past_run(db_session, project, cost="29.50")
    add_past_run(
        db_session,
        project,
        cost="0.00",
        cost_limit="0.50",
        status=RunStatus.RUNNING,
        finished_at=None,
    )
    model = FakeModel(["never sent"])

    outcome = await start_run(db_session, project, model)

    assert outcome.status == RunStatus.BUDGET_REFUSED


async def test_a_run_abandoned_by_a_crash_counts_only_what_it_spent(
    db_session: Session, project: Project
) -> None:
    add_past_run(db_session, project, cost="29.50")
    long_ago = utcnow() - timedelta(hours=1)
    add_past_run(
        db_session,
        project,
        cost="0.10",
        cost_limit="0.50",
        status=RunStatus.RUNNING,
        started_at=long_ago,
        finished_at=None,
    )
    model = FakeModel(["answer"])

    outcome = await start_run(db_session, project, model)

    assert outcome.status == RunStatus.SUCCEEDED


async def test_the_step_limit_stops_a_run(db_session: Session, project: Project) -> None:
    model = FakeModel(["never sent"])

    outcome = await start_run(db_session, project, model, settings_with(run_max_requests=0))

    assert outcome.status == RunStatus.LIMIT_REACHED
    assert model.requests_made == 0


async def test_the_time_limit_stops_a_run(db_session: Session, project: Project) -> None:
    async def slow_answer(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        await asyncio.sleep(5)
        raise AssertionError("the time limit should have stopped the run")

    model = FunctionModel(slow_answer, model_name="claude-opus-5-6")

    outcome = await start_run(db_session, project, model, settings_with(run_timeout_seconds=0.1))

    assert outcome.status == RunStatus.LIMIT_REACHED
    run = db_session.get_one(AgentRun, outcome.run_id)
    assert run.finished_at is not None


async def test_a_model_refusal_is_recorded(db_session: Session, project: Project) -> None:
    def refuse(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[], finish_reason="content_filter")

    model = FunctionModel(refuse, model_name="claude-opus-5-6")

    outcome = await start_run(db_session, project, model)

    assert outcome.status == RunStatus.MODEL_REFUSED


async def test_tests_cannot_reach_the_real_model(db_session: Session, project: Project) -> None:
    model = build_model(settings_with(anthropic_api_key=SecretStr("not-a-real-key")))

    with pytest.raises(RuntimeError, match="ALLOW_MODEL_REQUESTS"):
        await start_run(db_session, project, model)

    run = db_session.scalars(select(AgentRun).where(AgentRun.project_id == project.id)).one()
    assert run.status == RunStatus.FAILED
    assert run.cost_usd == 0


def test_a_missing_key_is_reported_clearly() -> None:
    with pytest.raises(ModelNotConfiguredError, match="ANTHROPIC_API_KEY"):
        build_model(settings_with(anthropic_api_key=None))


async def test_a_prompt_too_large_for_the_money_left_is_never_sent(
    db_session: Session, project: Project
) -> None:
    add_past_run(db_session, project, cost="29.97")
    model = FakeModel(["never sent"])
    # About 10,000 tokens of input would cost $0.04, more than the $0.03 left.
    long_prompt = "Background notes. " * 1_700

    outcome = await start_run(db_session, project, model, prompt=long_prompt)

    assert outcome.status == RunStatus.LIMIT_REACHED
    assert model.requests_made == 0
