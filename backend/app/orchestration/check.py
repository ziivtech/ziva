"""Make one tiny real model call, with the normal limits and records, to confirm the key works.

Usage: python -m app.orchestration.check --project "Project name"
"""

import argparse
import asyncio
import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.llm.adapter import ModelNotConfiguredError, build_model
from app.orchestration.runner import RunRequest, run_agent
from app.projects.models import Project

CHECK_PROMPT = "Reply with the single word: ready"


async def check(project_name: str) -> int:
    settings = get_settings()
    try:
        model = build_model(settings)
    except ModelNotConfiguredError as error:
        print(error)
        return 1
    with Session(get_engine()) as db:
        project = db.scalar(select(Project).where(func.lower(Project.name) == project_name.lower()))
        if project is None:
            print(f"No project named {project_name!r}.")
            return 1
        request = RunRequest(
            project_id=project.id,
            agent="system-check",
            agent_version="1",
            instructions="You are checking that the connection works. Be brief.",
            prompt=CHECK_PROMPT,
        )
        outcome = await run_agent(db, request, model=model, settings=settings)
    print(f"Status: {outcome.status}")
    print(f"Reply:  {outcome.output or outcome.error}")
    print(f"Cost:   ${outcome.cost_usd}")
    return 0 if outcome.output else 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Name of the project to record the run in")
    sys.exit(asyncio.run(check(parser.parse_args().project)))


if __name__ == "__main__":
    main()
