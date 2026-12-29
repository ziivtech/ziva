"""Chat endpoints. A reply streams back as newline-delimited JSON events:

{"type": "message", "message": {...}}   the CEO's message, as saved
{"type": "text", "text": "..."}          a piece of ZIVA's reply, as it is written
{"type": "done", "message": {...}}       ZIVA's reply, as saved (it may carry an error)
{"type": "error", "detail": "..."}       something went wrong inside ZIVA itself
"""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from app.auth.dependencies import CurrentUser, DbSession
from app.chat.service import (
    add_ceo_message,
    list_messages,
    message_data,
    prompt_for,
    reply_in_progress,
    write_reply,
)
from app.clock import utcnow
from app.config import get_settings
from app.db import SessionFactory, get_session_factory
from app.llm.dependencies import AgentModel
from app.planning.service import project_status_text
from app.projects.dependencies import CurrentProject

router = APIRouter(prefix="/api/projects/{project_id}/chat", tags=["chat"])

INTERNAL_ERROR = "ZIVA ran into an internal error. It has been logged."
# Replies run as tasks so they finish even if the page closes; this keeps them referenced.
_replies_running: set[asyncio.Task[None]] = set()


class ChatMessageIn(BaseModel):
    text: str = Field(max_length=4000)

    @field_validator("text")
    @classmethod
    def text_is_not_blank(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("Write a message first.")
        return text


@router.get("/messages")
def get_messages(project: CurrentProject, db: DbSession) -> list[dict[str, Any]]:
    return [message_data(message) for message in list_messages(db, project.id)]


@router.post("/messages")
def send_message(
    body: ChatMessageIn,
    project: CurrentProject,
    user: CurrentUser,
    db: DbSession,
    model: AgentModel,
    sessions: Annotated[SessionFactory, Depends(get_session_factory)],
) -> StreamingResponse:
    settings = get_settings()
    if reply_in_progress(db, project.id, settings, utcnow()):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="ZIVA is still replying.")
    earlier = list_messages(db, project.id)
    sent = add_ceo_message(db, project=project, author=user, text=body.text)
    prompt = prompt_for(project, project_status_text(db, project.id), earlier, sent.content)
    first_event = {"type": "message", "message": message_data(sent)}

    async def events() -> AsyncIterator[str]:
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        async def on_text(piece: str) -> None:
            queue.put_nowait({"type": "text", "text": piece})

        async def reply() -> None:
            try:
                saved = await write_reply(
                    sessions,
                    project_id=project.id,
                    prompt=prompt,
                    model=model,
                    settings=settings,
                    on_text=on_text,
                )
                queue.put_nowait({"type": "done", "message": saved})
            except Exception:
                queue.put_nowait({"type": "error", "detail": INTERNAL_ERROR})
            finally:
                queue.put_nowait(None)

        task = asyncio.create_task(reply())
        _replies_running.add(task)
        task.add_done_callback(_replies_running.discard)
        yield _line(first_event)
        while (event := await queue.get()) is not None:
            yield _line(event)

    return StreamingResponse(events(), media_type="application/x-ndjson")


def _line(event: dict[str, Any]) -> str:
    return json.dumps(event) + "\n"
