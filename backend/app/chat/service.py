"""Chat messages, and ZIVA's replies to them."""

import logging
import uuid
from datetime import datetime, timedelta
from typing import Any

from pydantic_ai.models import Model
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activity.models import AgentRun, RunStatus
from app.audit.models import ActorType
from app.audit.service import record
from app.auth.models import User
from app.chat.models import ChatMessage, Speaker
from app.config import Settings
from app.db import SessionFactory
from app.orchestration.runner import TextListener, run_named_agent
from app.projects.models import Project

logger = logging.getLogger(__name__)

# ZIVA sees the most recent part of the conversation, up to both limits.
HISTORY_MESSAGES = 20
HISTORY_CHARS = 12_000


def list_messages(db: Session, project_id: uuid.UUID) -> list[ChatMessage]:
    query = (
        select(ChatMessage)
        .where(ChatMessage.project_id == project_id)
        .order_by(ChatMessage.created_at, ChatMessage.id)
    )
    return list(db.scalars(query))


def add_ceo_message(db: Session, *, project: Project, author: User, text: str) -> ChatMessage:
    message = ChatMessage(project_id=project.id, role=Speaker.CEO, content=text.strip())
    db.add(message)
    db.flush()
    record(
        db,
        actor_type=ActorType.USER,
        actor_id=str(author.id),
        project_id=project.id,
        action="chat.message_sent",
        subject_type="chat_message",
        subject_id=str(message.id),
        details={"characters": len(message.content)},
    )
    db.commit()
    return message


def reply_in_progress(
    db: Session, project_id: uuid.UUID, settings: Settings, now: datetime
) -> bool:
    """Whether ZIVA is still answering in this project; one reply at a time keeps order clear."""
    longest_possible_run = timedelta(seconds=settings.run_timeout_seconds + 60)
    running = db.scalar(
        select(AgentRun.id)
        .where(
            AgentRun.project_id == project_id,
            AgentRun.agent == "ziva",
            AgentRun.task_id.is_(None),
            AgentRun.status == RunStatus.RUNNING,
            AgentRun.started_at > now - longest_possible_run,
        )
        .limit(1)
    )
    return running is not None


def prompt_for(project: Project, status: str, earlier: list[ChatMessage], latest: str) -> str:
    """The project, its real status, the recent conversation and the new message."""
    lines = _recent_lines(earlier)
    parts = [f"Project: {project.name}"]
    if project.description:
        parts.append(f"Project description: {project.description}")
    parts.append(f"Project status, from ZIVA's records:\n{status}")
    if lines:
        parts.append("Earlier in this conversation:\n" + "\n\n".join(lines))
    parts.append(f"The CEO's new message:\n{latest}")
    return "\n\n".join(parts)


def _recent_lines(messages: list[ChatMessage]) -> list[str]:
    lines: list[str] = []
    used = 0
    for message in reversed(messages[-HISTORY_MESSAGES:]):
        if message.error:
            continue
        line = f"{message.role.upper()}: {message.content}"
        used += len(line)
        if used > HISTORY_CHARS:
            break
        lines.append(line)
    return list(reversed(lines))


async def write_reply(
    sessions: SessionFactory,
    *,
    project_id: uuid.UUID,
    prompt: str,
    model: Model,
    settings: Settings,
    on_text: TextListener,
) -> dict[str, Any]:
    """Run ZIVA on the prompt, passing text on as it arrives, and save the reply.

    Uses its own session so the reply is saved even if the page that asked has gone.
    Returns the saved message as plain data.
    """
    received: list[str] = []

    async def pass_on(piece: str) -> None:
        received.append(piece)
        await on_text(piece)

    with sessions() as db:
        try:
            outcome = await run_named_agent(
                db,
                agent="ziva",
                project_id=project_id,
                prompt=prompt,
                model=model,
                settings=settings,
                on_text=pass_on,
            )
        except Exception:
            logger.exception("ZIVA's chat reply failed in project %s", project_id)
            db.rollback()
            raise
        succeeded = outcome.status == RunStatus.SUCCEEDED and outcome.output is not None
        message = ChatMessage(
            project_id=project_id,
            role=Speaker.ZIVA,
            content=(outcome.output if succeeded else "".join(received)) or "",
            run_id=outcome.run_id,
            error=None if succeeded else (outcome.error or "ZIVA could not reply."),
        )
        db.add(message)
        db.commit()
        return {**message_data(message), "cost_usd": str(outcome.cost_usd)}


def message_data(message: ChatMessage) -> dict[str, Any]:
    return {
        "id": str(message.id),
        "role": str(message.role),
        "content": message.content,
        "error": message.error,
        "run_id": str(message.run_id) if message.run_id else None,
        "created_at": message.created_at.isoformat(),
    }
