"""How much an agent run may spend, given what has been spent already.

A run that is still going counts at its full cost limit, so two runs started at once cannot
both spend the same remaining money. A run that has gone quiet for longer than any run can
last (after a crash) counts at the cost recorded so far instead.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import ColumnElement, and_, case, func, select, text
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.config import Settings


class BudgetScope(StrEnum):
    TASK = "task"
    OBJECTIVE = "objective"
    MONTH = "month"


@dataclass(frozen=True)
class Allowance:
    """The most a new run may spend, and which limit set that amount."""

    amount: Decimal
    limited_by: BudgetScope


def lock_budgets(db: Session) -> None:
    """Hold the budget lock until the transaction ends, so budget checks run one at a time."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('ziva.budgets'))"))


def month_start(now: datetime) -> datetime:
    # Ghana is on UTC all year, so the UTC month is also the local month.
    return now.astimezone(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def allowance_for(
    db: Session,
    settings: Settings,
    *,
    now: datetime,
    objective_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
) -> Allowance:
    """The smallest of what is left in each limit that applies.

    A run outside any task still gets the per-task limit as its own cap.
    """
    counted = _counted_cost(settings, now)
    left = {
        BudgetScope.MONTH: settings.budget_month_usd
        - _spent(db, counted, AgentRun.started_at >= month_start(now)),
        BudgetScope.TASK: settings.budget_task_usd
        - (_spent(db, counted, AgentRun.task_id == task_id) if task_id else Decimal(0)),
    }
    if objective_id:
        left[BudgetScope.OBJECTIVE] = settings.budget_objective_usd - _spent(
            db, counted, AgentRun.objective_id == objective_id
        )
    scope = min(left, key=lambda name: left[name])
    return Allowance(amount=max(left[scope], Decimal(0)), limited_by=scope)


def _counted_cost(settings: Settings, now: datetime) -> ColumnElement[Decimal]:
    longest_possible_run = timedelta(seconds=settings.run_timeout_seconds + 60)
    may_still_be_running = and_(
        AgentRun.status == RunStatus.RUNNING,
        AgentRun.started_at > now - longest_possible_run,
    )
    return case(
        (may_still_be_running, func.greatest(AgentRun.cost_limit_usd, AgentRun.cost_usd)),
        else_=AgentRun.cost_usd,
    )


def _spent(db: Session, counted: ColumnElement[Decimal], condition: ColumnElement[bool]) -> Decimal:
    total = db.scalar(select(func.coalesce(func.sum(counted), 0)).where(condition))
    return Decimal(total or 0)
