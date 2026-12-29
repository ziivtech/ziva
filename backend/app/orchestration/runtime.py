"""What background work needs to run agents: database sessions, the model and settings.

Durable workflows run outside any request, so they cannot use FastAPI dependencies. They take
these from here instead, and tests replace them with the fake model and the test session.
"""

from collections.abc import Callable
from dataclasses import dataclass

from pydantic_ai.models import Model

from app.config import Settings, get_settings
from app.db import SessionFactory, get_session_factory
from app.llm.adapter import build_model


@dataclass(frozen=True)
class Runtime:
    sessions: SessionFactory
    model: Callable[[], Model]
    settings: Settings


_override: Runtime | None = None


def get_runtime() -> Runtime:
    if _override is not None:
        return _override
    settings = get_settings()
    return Runtime(
        sessions=get_session_factory(), model=lambda: build_model(settings), settings=settings
    )


def override_runtime(runtime: Runtime | None) -> None:
    """For tests: use this runtime instead of the real one, or None to go back."""
    global _override
    _override = runtime
