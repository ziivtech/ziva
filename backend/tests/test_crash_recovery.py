"""Crash recovery: kill the server process in the middle of approved work, start it again, and
check the work resumes where it stopped, without doing or paying for finished tasks twice.

The work runs in separate processes (tests/crash_drill.py) on a database of its own, because
killing a process is the only honest way to test a crash, and its data must really be committed.
"""

import os
import subprocess
import sys
import threading
import uuid
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pyotp
import pytest
from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.approvals.models import Approval
from app.approvals.service import Decision, decide
from app.audit.models import AuditEntry
from app.auth.service import create_ceo
from app.clock import utcnow
from app.db import sqlalchemy_url
from app.planning.models import Document, Objective, ObjectiveStatus, Task, TaskStatus
from app.planning.schema import PlanDraft
from app.planning.service import create_objective, save_plan
from app.projects.service import create_project
from tests.test_planning import PLAN

BACKEND = Path(__file__).resolve().parent.parent
CRASH_TIMEOUT_SECONDS = 60


def _with_database(url: str, name: str) -> str:
    return url.rsplit("/", 1)[0] + "/" + name


@pytest.fixture
def drill_env() -> Iterator[dict[str, str]]:
    """A fresh, migrated database and DBOS system database for the drill alone."""
    test_url = os.environ["TEST_DATABASE_URL"]
    app_db, system_db = "ziva_crash_drill", "ziva_crash_drill_dbos"
    admin = create_engine(sqlalchemy_url(test_url), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        for name in (app_db, system_db):
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{app_db}"'))
    admin.dispose()
    env = {
        **os.environ,
        "DATABASE_URL": _with_database(test_url, app_db),
        "DRILL_DBOS_URL": _with_database(test_url, system_db),
    }
    # The commands below are fixed by this test; nothing in them comes from outside.
    migrated = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
    )
    assert migrated.returncode == 0, migrated.stderr
    yield env


@pytest.fixture
def drill_db(drill_env: dict[str, str]) -> Iterator[Engine]:
    engine = create_engine(sqlalchemy_url(drill_env["DATABASE_URL"]))
    yield engine
    engine.dispose()


def approved_objective(engine: Engine) -> uuid.UUID:
    """The state just after the CEO approves a two-task plan, committed for real."""
    with Session(engine) as db:
        ceo = create_ceo(
            db,
            email="ceo@ziiv.example",
            password="correct horse battery",
            totp_secret=pyotp.random_base32(),
            verified_counter=0,
        )
        project = create_project(db, creator=ceo, name="School fees", description="")
        objective = create_objective(
            db, project=project, author=ceo, text="Plan reminders", now=utcnow()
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
        draft = PlanDraft.model_validate(PLAN)
        save_plan(db, objective=objective, draft=draft, run_id=run.id, now=utcnow())
        approval = db.scalars(select(Approval).where(Approval.objective_id == objective.id)).one()
        decide(
            db,
            project_id=project.id,
            approval_id=approval.id,
            decision=Decision.APPROVE,
            shown_hash=approval.content_hash,
            user=ceo,
            now=utcnow(),
        )
        return objective.id


def drill(mode: str, objective_id: uuid.UUID, env: dict[str, str]) -> subprocess.Popen[str]:
    return subprocess.Popen(  # noqa: S603
        [sys.executable, "-m", "tests.crash_drill", mode, str(objective_id)],
        cwd=BACKEND,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def kill_when_task_2_starts(process: subprocess.Popen[str]) -> list[str]:
    """Read the process's output until it is inside task 2, then kill it without warning."""
    guard = threading.Timer(CRASH_TIMEOUT_SECONDS, process.kill)
    guard.start()
    lines: list[str] = []
    assert process.stdout is not None
    try:
        for line in process.stdout:
            lines.append(line)
            if line.strip() == "TASK2_STARTED":
                process.kill()
                break
    finally:
        guard.cancel()
        process.wait()
    return lines


def runs_for(db: Session, task: Task) -> list[AgentRun]:
    return list(db.scalars(select(AgentRun).where(AgentRun.task_id == task.id)))


def test_work_resumes_after_the_server_is_killed(
    drill_env: dict[str, str], drill_db: Engine
) -> None:
    objective_id = approved_objective(drill_db)

    output = kill_when_task_2_starts(drill("crash", objective_id, drill_env))

    assert "TASK2_STARTED\n" in output, "".join(output[-30:])
    with Session(drill_db) as db:
        first, second = db.scalars(
            select(Task).where(Task.objective_id == objective_id).order_by(Task.position)
        ).all()
        assert (first.status, second.status) == (TaskStatus.DONE, TaskStatus.RUNNING)
        assert db.get_one(Objective, objective_id).status == ObjectiveStatus.WORKING
        assert [run.status for run in runs_for(db, second)] == [RunStatus.RUNNING]

    resumed = drill("resume", objective_id, drill_env)
    out, _ = resumed.communicate(timeout=CRASH_TIMEOUT_SECONDS * 2)

    assert resumed.returncode == 0, out[-3000:]
    assert "STATUS done" in out, out[-3000:]
    # Only task 2 needed the model again: task 1's finished document was not redone.
    assert "REQUESTS 1" in out
    with Session(drill_db) as db:
        documents = db.scalars(select(Document).where(Document.objective_id == objective_id))
        assert sorted(document.agent for document in documents) == ["ananse", "nyansa"]
        assert [run.status for run in runs_for(db, first)] == [RunStatus.SUCCEEDED]
        second_runs = sorted(runs_for(db, second), key=lambda run: run.started_at)
        assert [run.status for run in second_runs] == [RunStatus.FAILED, RunStatus.SUCCEEDED]
        assert second_runs[0].error == "Interrupted: the server stopped during this run."
        interrupted = db.scalar(select(func.count()).where(AuditEntry.action == "run.interrupted"))
        assert interrupted == 1
