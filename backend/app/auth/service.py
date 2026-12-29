"""Creating the CEO account and checking sign-in attempts."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.audit import ActorType, record
from app.auth import passwords, totp
from app.auth.models import User
from app.config import get_settings


class AccountExistsError(Exception):
    """Milestone 1 has exactly one account: the CEO."""


class LoginOutcome(StrEnum):
    OK = "ok"
    INVALID = "invalid"
    LOCKED = "locked"


@dataclass(frozen=True)
class LoginResult:
    outcome: LoginOutcome
    user: User | None = None


def normalise_email(email: str) -> str:
    return email.strip().lower()


def create_ceo(
    db: Session, *, email: str, password: str, totp_secret: str, verified_counter: int
) -> User:
    """Create the single CEO account. The authenticator must already be confirmed."""
    if db.scalar(select(exists().select_from(User))):
        raise AccountExistsError("An account already exists.")
    problem = passwords.check_strength(password)
    if problem:
        raise ValueError(problem)

    user = User(
        email=normalise_email(email),
        password_hash=passwords.hash_password(password),
        totp_secret_encrypted=totp.encrypt_secret(totp_secret),
        totp_last_counter=verified_counter,
        failed_login_count=0,
    )
    db.add(user)
    db.flush()
    record(
        db,
        actor_type=ActorType.SYSTEM,
        action="auth.ceo_created",
        subject_type="user",
        subject_id=str(user.id),
    )
    return user


def authenticate(
    db: Session, *, email: str, password: str, code: str, now: datetime, ip: str | None
) -> LoginResult:
    """Check one sign-in attempt and record it. The caller commits."""
    user = db.scalar(select(User).where(User.email == normalise_email(email)).with_for_update())
    if user is None:
        passwords.spend_equal_time()
        _record_failure(db, None, reason="unknown_account", ip=ip)
        return LoginResult(LoginOutcome.INVALID)

    if user.locked_until is not None and user.locked_until > now:
        _record_failure(db, user, reason="locked", ip=ip)
        return LoginResult(LoginOutcome.LOCKED)

    if not passwords.verify_password(user.password_hash, password):
        _register_failure(db, user, now=now, reason="wrong_password", ip=ip)
        return LoginResult(LoginOutcome.INVALID)

    secret = totp.decrypt_secret(user.totp_secret_encrypted)
    counter = totp.matching_counter(secret, code, now, user.totp_last_counter)
    if counter is None:
        _register_failure(db, user, now=now, reason="wrong_or_reused_code", ip=ip)
        return LoginResult(LoginOutcome.INVALID)

    user.failed_login_count = 0
    user.locked_until = None
    user.totp_last_counter = counter
    if passwords.needs_rehash(user.password_hash):
        user.password_hash = passwords.hash_password(password)
    record(
        db,
        actor_type=ActorType.USER,
        actor_id=str(user.id),
        action="auth.login_succeeded",
        details={"ip": ip},
    )
    return LoginResult(LoginOutcome.OK, user)


def _register_failure(
    db: Session, user: User, *, now: datetime, reason: str, ip: str | None
) -> None:
    settings = get_settings()
    user.failed_login_count += 1
    _record_failure(db, user, reason=reason, ip=ip)
    if user.failed_login_count >= settings.login_max_failures:
        user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
        user.failed_login_count = 0
        record(
            db,
            actor_type=ActorType.SYSTEM,
            action="auth.account_locked",
            subject_type="user",
            subject_id=str(user.id),
            details={"until": user.locked_until.isoformat()},
        )


def _record_failure(db: Session, user: User | None, *, reason: str, ip: str | None) -> None:
    record(
        db,
        actor_type=ActorType.USER,
        actor_id=str(user.id) if user else None,
        action="auth.login_failed",
        details={"reason": reason, "ip": ip},
    )
