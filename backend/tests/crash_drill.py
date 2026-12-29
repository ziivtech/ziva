"""Run approved work in a process of its own, for the crash-recovery test.

`crash`: start the work and hang inside the second task's model call, after printing
TASK2_STARTED, so the test can kill the process there as a power cut would.
`resume`: start DBOS, which resumes the interrupted work, wait for it to end, and print how
many model requests this process made.

Both use the fake model and the database in DATABASE_URL. Run by tests/test_crash_recovery.py.
"""

import asyncio
import os
import sys
import time
import uuid

from pydantic_ai import models
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models.function import AgentInfo

from app.config import get_settings
from app.db import get_session_factory
from app.llm.fake import FakeModel, FakeReply
from app.orchestration.durable import launch_workflows, stop_workflows
from app.orchestration.runtime import Runtime, override_runtime
from app.planning.models import Objective, ObjectiveStatus
from app.work.workflow import start_work

models.ALLOW_MODEL_REQUESTS = False

REQUIREMENTS = "# Requirements\n1. Must remind parents by SMS."
DESIGN = "# Design\nA daily job sends the reminders."
WAIT_SECONDS = 90


class HangsInSecondTask(FakeModel):
    def _next_reply(self, messages: list[ModelMessage], info: AgentInfo) -> FakeReply:
        if self.requests_made == 1:
            print("TASK2_STARTED", flush=True)
            time.sleep(WAIT_SECONDS)
        return super()._next_reply(messages, info)


def use(model: FakeModel) -> None:
    override_runtime(
        Runtime(sessions=get_session_factory(), model=lambda: model, settings=get_settings())
    )


async def crash(objective_id: uuid.UUID) -> None:
    use(HangsInSecondTask([REQUIREMENTS, DESIGN]))
    launch_workflows(get_settings(), system_database_url=os.environ["DRILL_DBOS_URL"])
    handle = await start_work(objective_id)
    await handle.get_result()


def resume(objective_id: uuid.UUID) -> None:
    model = FakeModel([DESIGN])
    use(model)
    launch_workflows(get_settings(), system_database_url=os.environ["DRILL_DBOS_URL"])
    deadline = time.monotonic() + WAIT_SECONDS
    try:
        while time.monotonic() < deadline:
            with get_session_factory()() as db:
                status = db.get_one(Objective, objective_id).status
            if status in (ObjectiveStatus.DONE, ObjectiveStatus.FAILED):
                break
            time.sleep(0.2)
        print(f"STATUS {status}", flush=True)
        print(f"REQUESTS {model.requests_made}", flush=True)
    finally:
        stop_workflows()


if __name__ == "__main__":
    mode, objective = sys.argv[1], uuid.UUID(sys.argv[2])
    if mode == "crash":
        asyncio.run(crash(objective))
    else:
        resume(objective)
