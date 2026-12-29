from datetime import UTC, datetime


def utcnow() -> datetime:
    """The current time in UTC. Code that needs the time takes it from here or a parameter."""
    return datetime.now(UTC)
