"""FastAPI dependencies that require a signed-in user."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.models import AuthSession, User
from app.auth.sessions import COOKIE_NAME, find_active_session
from app.clock import utcnow
from app.db import get_session

DbSession = Annotated[Session, Depends(get_session)]

# Also tells the browser to drop a stale cookie, so the app's sign-in redirect cannot loop.
_NOT_SIGNED_IN = HTTPException(
    status.HTTP_401_UNAUTHORIZED,
    detail="Not signed in.",
    headers={"set-cookie": f"{COOKIE_NAME}=; Max-Age=0; Path=/; HttpOnly; SameSite=strict"},
)


def require_session(request: Request, db: DbSession) -> AuthSession:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise _NOT_SIGNED_IN
    auth_session = find_active_session(db, token, now=utcnow())
    if auth_session is None:
        raise _NOT_SIGNED_IN
    db.commit()  # saves the last_seen_at refresh
    return auth_session


CurrentSession = Annotated[AuthSession, Depends(require_session)]


def current_user(auth_session: CurrentSession) -> User:
    return auth_session.user


CurrentUser = Annotated[User, Depends(current_user)]
