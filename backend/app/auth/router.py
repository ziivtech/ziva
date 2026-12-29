from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from app.audit import ActorType, record
from app.auth import passwords
from app.auth.dependencies import CurrentSession, CurrentUser, DbSession
from app.auth.service import LoginOutcome, authenticate
from app.auth.sessions import COOKIE_NAME, revoke, start_session
from app.clock import utcnow
from app.config import get_settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=passwords.MAX_LENGTH)
    code: str = Field(pattern=r"^\d{6}$")


class Me(BaseModel):
    email: str


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response, db: DbSession) -> Me:
    now = utcnow()
    ip = request.client.host if request.client else None
    result = authenticate(
        db, email=body.email, password=body.password, code=body.code, now=now, ip=ip
    )
    if result.outcome is not LoginOutcome.OK or result.user is None:
        db.commit()  # keep the failure count and the audit entry
        if result.outcome is LoginOutcome.LOCKED:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed attempts. Try again later.",
            )
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Email, password or code is incorrect."
        )

    token, _ = start_session(
        db, result.user, now=now, ip=ip, user_agent=request.headers.get("user-agent")
    )
    db.commit()
    _set_session_cookie(response, token)
    return Me(email=result.user.email)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(auth_session: CurrentSession, response: Response, db: DbSession) -> None:
    revoke(auth_session, now=utcnow())
    record(
        db,
        actor_type=ActorType.USER,
        actor_id=str(auth_session.user_id),
        action="auth.logout",
    )
    db.commit()
    response.delete_cookie(COOKIE_NAME, path="/")


@router.get("/me")
def me(user: CurrentUser) -> Me:
    return Me(email=user.email)


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.session_max_hours * 3600,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="strict",
    )
