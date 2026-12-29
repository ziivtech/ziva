"""Run one agent within its step, time and cost limits, and record the run.

The cost limit is enforced before every model request: the output allowance (`max_tokens`)
is cut to what the money left can pay for, after an estimate of the request's input cost.
If not even a short answer fits, the run stops without calling the model again.
"""

import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel
from pydantic_ai import Agent, NativeOutput, RunContext
from pydantic_ai.exceptions import AgentRunError, ContentFilterError, UsageLimitExceeded
from pydantic_ai.messages import ModelMessagesTypeAdapter, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai.settings import ModelSettings
from pydantic_ai.usage import RunUsage, UsageLimits
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.audit.models import ActorType
from app.audit.service import record
from app.budgets.service import allowance_for, lock_budgets
from app.clock import utcnow
from app.config import Settings
from app.gateway.service import Gateway, RunSpend
from app.gateway.tools import ToolRegistry, default_registry
from app.instructions.loader import InstructionsError, load_agent
from app.llm.adapter import request_settings
from app.llm.prices import (
    PRICE_TABLE_VERSION,
    cost_of,
    is_priced,
    price_for,
    rounded_cost,
    tokens_affordable,
)

# Thinking counts towards max_tokens, so an allowance below this could not produce an answer.
MIN_USEFUL_OUTPUT_TOKENS = 1_024
# Text is rarely under three characters per token, so this overestimates input, never under.
CHARS_PER_TOKEN_ESTIMATE = 3
ERROR_TEXT_LIMIT = 500


@dataclass(frozen=True)
class RunRequest:
    project_id: uuid.UUID
    agent: str
    agent_version: str
    instructions: str
    prompt: str
    objective_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None


@dataclass(frozen=True)
class RunOutcome:
    run_id: uuid.UUID
    status: RunStatus
    output: str | None
    cost_usd: Decimal
    error: str | None


# Receives each piece of reply text as the model writes it.
TextListener = Callable[[str], Awaitable[None]]


class CostLimitReachedError(Exception):
    """The money left in this run cannot pay for another model request."""


@dataclass
class RunTracker:
    """What one run has used so far: model tokens, and money spent by its tools."""

    model_name: str
    usage: RunUsage = field(default_factory=RunUsage)
    spend: RunSpend = field(default_factory=RunSpend)

    def model_cost(self) -> Decimal:
        return cost_of(self.usage, self.model_name)

    def total_cost(self) -> Decimal:
        return self.model_cost() + self.spend.tools_usd


@dataclass
class CostGuard:
    """Works out each request's `max_tokens` from the money this run has left."""

    settings: Settings
    model_name: str
    cost_limit: Decimal
    instructions: str
    spend: RunSpend

    def settings_for(self, ctx: RunContext[None]) -> ModelSettings:
        spent = cost_of(ctx.usage, self.model_name) + self.spend.tools_usd
        left = self.cost_limit - spent - self._input_estimate(ctx)
        affordable = tokens_affordable(left, price_for(self.model_name).output)
        if affordable < MIN_USEFUL_OUTPUT_TOKENS:
            raise CostLimitReachedError(f"Cost limit of ${self.cost_limit} reached.")
        max_tokens = min(self.settings.run_max_output_tokens, affordable)
        return request_settings(self.settings, max_tokens=max_tokens)

    def _input_estimate(self, ctx: RunContext[None]) -> Decimal:
        chars = len(self.instructions) + len(ModelMessagesTypeAdapter.dump_json(ctx.messages))
        tokens = chars // CHARS_PER_TOKEN_ESTIMATE
        return Decimal(tokens) * price_for(self.model_name).input / Decimal(1_000_000)


async def run_named_agent(
    db: Session,
    *,
    agent: str,
    project_id: uuid.UUID,
    prompt: str,
    model: Model,
    settings: Settings,
    objective_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
    tools: ToolRegistry | None = None,
    on_text: TextListener | None = None,
    output_type: type[BaseModel] | None = None,
) -> RunOutcome:
    """Run an agent with its instructions from the agents/ folder.

    If the instructions are missing or broken, the run is recorded as failed and the model
    is never called: an agent never works from partial instructions.
    """
    try:
        instructions = load_agent(settings.agents_dir, agent)
    except InstructionsError as error:
        return _record_unstartable(db, agent, project_id, model.model_name, error)
    request = RunRequest(
        project_id=project_id,
        agent=agent,
        agent_version=instructions.version,
        instructions=instructions.text,
        prompt=prompt,
        objective_id=objective_id,
        task_id=task_id,
    )
    return await run_agent(
        db,
        request,
        model=model,
        settings=settings,
        tools=tools,
        on_text=on_text,
        output_type=output_type,
    )


async def run_agent(
    db: Session,
    request: RunRequest,
    *,
    model: Model,
    settings: Settings,
    tools: ToolRegistry | None = None,
    now: datetime | None = None,
    on_text: TextListener | None = None,
    output_type: type[BaseModel] | None = None,
) -> RunOutcome:
    """Run an agent within its limits and record the run.

    With `on_text`, model replies are streamed: each piece of text is passed on as it arrives.
    With `output_type`, the model must answer with data of that shape (using the provider's
    structured output), and the outcome's output is that data as JSON.
    """
    run = _start_run(db, request, model.model_name, settings, now or utcnow())
    if run.status == RunStatus.BUDGET_REFUSED:
        return _outcome(run)

    tracker = RunTracker(model.model_name)
    gateway = Gateway(
        db,
        run,
        tools if tools is not None else default_registry(settings),
        tracker.spend,
        tracker.model_cost,
    )
    offered = gateway.offered()
    agent: Agent[None, Any] = Agent(
        model,
        instructions=request.instructions,
        tools=gateway.tools(),
        output_type=NativeOutput(output_type) if output_type else str,
    )
    guard = CostGuard(
        settings, model.model_name, run.cost_limit_usd, request.instructions, tracker.spend
    )
    limits = UsageLimits(
        request_limit=settings.run_max_requests, tool_calls_limit=settings.run_max_tool_calls
    )
    try:
        async with agent.iter(
            request.prompt,
            model_settings=guard.settings_for,
            usage_limits=limits,
            timeout=settings.run_timeout_seconds,
        ) as agent_run:
            async for node in agent_run:
                if on_text is not None and Agent.is_model_request_node(node):
                    async with node.stream(agent_run.ctx) as stream:
                        async for piece in stream.stream_text(delta=True, debounce_by=None):
                            await on_text(piece)
                tracker.usage = agent_run.usage
                _save_usage(db, run, tracker)
                if Agent.is_call_tools_node(node):
                    _refuse_tools_not_offered(gateway, node.model_response.parts, offered)
            tracker.usage = agent_run.usage
            output = _as_text(agent_run.result.output) if agent_run.result else None
    except (CostLimitReachedError, UsageLimitExceeded, TimeoutError) as error:
        return _finish_run(db, run, tracker, RunStatus.LIMIT_REACHED, error=error)
    except ContentFilterError as error:
        return _finish_run(db, run, tracker, RunStatus.MODEL_REFUSED, error=error)
    except AgentRunError as error:
        return _finish_run(db, run, tracker, RunStatus.FAILED, error=error)
    except Exception as error:
        # A bug, not an agent failure: record the run as failed, then let it surface.
        _finish_run(db, run, tracker, RunStatus.FAILED, error=error)
        raise
    return _finish_run(db, run, tracker, RunStatus.SUCCEEDED, output=output)


def _refuse_tools_not_offered(gateway: Gateway, parts: Sequence[object], offered: set[str]) -> None:
    """Log calls to tools the agent was never given; the agent library answers them itself."""
    for part in parts:
        if isinstance(part, ToolCallPart) and part.tool_name not in offered:
            gateway.refuse(part.tool_name, part.args_as_dict(), "This agent has no such tool.")


def _start_run(
    db: Session, request: RunRequest, model_name: str, settings: Settings, now: datetime
) -> AgentRun:
    """Check the budget and record the run in one locked transaction."""
    lock_budgets(db)
    allowance = allowance_for(
        db, settings, now=now, objective_id=request.objective_id, task_id=request.task_id
    )
    refused = allowance.amount < _cheapest_useful_request(model_name)
    run = AgentRun(
        project_id=request.project_id,
        objective_id=request.objective_id,
        task_id=request.task_id,
        agent=request.agent,
        agent_version=request.agent_version,
        model=model_name,
        status=RunStatus.BUDGET_REFUSED if refused else RunStatus.RUNNING,
        cost_limit_usd=allowance.amount,
        price_version=PRICE_TABLE_VERSION if is_priced(model_name) else "unknown-model",
        started_at=now,
        finished_at=now if refused else None,
        error=f"No {allowance.limited_by} budget left." if refused else None,
    )
    db.add(run)
    db.flush()
    record(
        db,
        actor_type=ActorType.AGENT,
        actor_id=request.agent,
        project_id=request.project_id,
        action="run.budget_refused" if refused else "run.started",
        subject_type="agent_run",
        subject_id=str(run.id),
        details={
            "model": model_name,
            "agent_version": request.agent_version,
            "cost_limit_usd": str(allowance.amount),
            "limited_by": str(allowance.limited_by),
        },
    )
    db.commit()
    return run


def _record_unstartable(
    db: Session, agent: str, project_id: uuid.UUID, model_name: str, error: InstructionsError
) -> RunOutcome:
    now = utcnow()
    run = AgentRun(
        project_id=project_id,
        agent=agent,
        agent_version="unavailable",
        model=model_name,
        status=RunStatus.FAILED,
        cost_limit_usd=Decimal(0),
        price_version=PRICE_TABLE_VERSION,
        error=f"Instructions unavailable: {_describe(error)}",
        started_at=now,
        finished_at=now,
    )
    db.add(run)
    db.flush()
    record(
        db,
        actor_type=ActorType.SYSTEM,
        project_id=project_id,
        action="run.instructions_unavailable",
        subject_type="agent_run",
        subject_id=str(run.id),
        details={"agent": agent, "error": run.error},
    )
    db.commit()
    return _outcome(run)


def close_interrupted_runs(
    db: Session,
    *,
    project_id: uuid.UUID,
    agent: str,
    objective_id: uuid.UUID,
    task_id: uuid.UUID | None,
) -> int:
    """Close runs of this piece of work that a server stop cut off, before trying it again.

    Call this only from a durable workflow step: DBOS runs a workflow on one server at a time,
    so a run still marked as running here cannot really be running. The cost it had reached
    stays on record; without this, its full limit would stay reserved until it timed out.
    """
    same_task = AgentRun.task_id == task_id if task_id else AgentRun.task_id.is_(None)
    interrupted = db.scalars(
        select(AgentRun).where(
            AgentRun.project_id == project_id,
            AgentRun.agent == agent,
            AgentRun.objective_id == objective_id,
            same_task,
            AgentRun.status == RunStatus.RUNNING,
        )
    ).all()
    for run in interrupted:
        run.status = RunStatus.FAILED
        run.error = "Interrupted: the server stopped during this run."
        run.finished_at = utcnow()
        record(
            db,
            actor_type=ActorType.SYSTEM,
            project_id=project_id,
            action="run.interrupted",
            subject_type="agent_run",
            subject_id=str(run.id),
            details={"cost_usd": str(run.cost_usd)},
        )
    if interrupted:
        db.commit()
    return len(interrupted)


def _cheapest_useful_request(model_name: str) -> Decimal:
    return MIN_USEFUL_OUTPUT_TOKENS * price_for(model_name).output / Decimal(1_000_000)


def _save_usage(db: Session, run: AgentRun, tracker: RunTracker) -> None:
    """Store the spend so far, so a crash mid-run still leaves its real cost on record."""
    _copy_usage(run, tracker)
    db.commit()


def _finish_run(
    db: Session,
    run: AgentRun,
    tracker: RunTracker,
    status: RunStatus,
    *,
    output: str | None = None,
    error: BaseException | None = None,
) -> RunOutcome:
    run.status = status
    run.result = output
    run.error = _describe(error) if error else None
    run.finished_at = utcnow()
    _copy_usage(run, tracker)
    details: dict[str, Any] = {
        "status": str(status),
        "cost_usd": str(run.cost_usd),
        "requests": run.requests,
        "input_tokens": run.input_tokens,
        "output_tokens": run.output_tokens,
    }
    if run.error:
        details["error"] = run.error
    record(
        db,
        actor_type=ActorType.AGENT,
        actor_id=run.agent,
        project_id=run.project_id,
        action="run.finished",
        subject_type="agent_run",
        subject_id=str(run.id),
        details=details,
    )
    db.commit()
    return _outcome(run)


def _copy_usage(run: AgentRun, tracker: RunTracker) -> None:
    usage = tracker.usage
    run.cost_usd = rounded_cost(tracker.total_cost())
    run.requests = usage.requests
    run.input_tokens = usage.input_tokens
    run.output_tokens = usage.output_tokens
    run.cache_write_tokens = usage.cache_write_tokens
    run.cache_read_tokens = usage.cache_read_tokens


def _as_text(output: object) -> str:
    return output.model_dump_json() if isinstance(output, BaseModel) else str(output)


def _describe(error: BaseException) -> str:
    message = str(error) or type(error).__name__
    return message[:ERROR_TEXT_LIMIT]


def _outcome(run: AgentRun) -> RunOutcome:
    return RunOutcome(
        run_id=run.id, status=run.status, output=run.result, cost_usd=run.cost_usd, error=run.error
    )
