"""Server-side sessions. The browser holds a random token; the database holds its hash."""

import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import AuthSession, User
from app.config import get_settings

COOKIE_NAME = "ziva_session"
# Avoid a database write on every request: refresh last_seen_at at most this often.
_TOUCH_INTERVAL = timedelta(minutes=1)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(
    db: Session, user: User, *, now: datetime, ip: str | None, user_agent: str | None
) -> tuple[str, AuthSession]:
    """Create a session and return the token for the cookie with the stored session."""
    token = secrets.token_urlsafe(32)
    auth_session = AuthSession(
        user_id=user.id,
        token_hash=hash_token(token),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(hours=get_settings().session_max_hours),
        ip=ip,
        user_agent=(user_agent or "")[:300] or None,
    )
    db.add(auth_session)
    db.flush()
    return token, auth_session


def find_active_session(db: Session, token: str, *, now: datetime) -> AuthSession | None:
    """Return the session for a token if it is not revoked, expired or idle for too long."""
    auth_session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    if auth_session is None or auth_session.revoked_at is not None:
        return None
    idle_limit = timedelta(minutes=get_settings().session_idle_minutes)
    if now >= auth_session.expires_at or now - auth_session.last_seen_at >= idle_limit:
        return None
    if now - auth_session.last_seen_at >= _TOUCH_INTERVAL:
        auth_session.last_seen_at = now
    return auth_session


def revoke(auth_session: AuthSession, *, now: datetime) -> None:
    auth_session.revoked_at = now
