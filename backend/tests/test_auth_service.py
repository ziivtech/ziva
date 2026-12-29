from datetime import timedelta

import pyotp
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import passwords
from app.auth.service import AccountExistsError, LoginOutcome, authenticate, create_ceo
from app.auth.sessions import find_active_session, start_session
from app.clock import utcnow
from tests.conftest import Ceo


def test_secrets_are_never_stored_in_plain_text(ceo: Ceo) -> None:
    assert ceo.user.password_hash.startswith("$argon2id$")
    assert ceo.password not in ceo.user.password_hash
    assert ceo.totp.secret not in ceo.user.totp_secret_encrypted


def test_only_one_account_can_exist(db_session: Session, ceo: Ceo) -> None:
    with pytest.raises(AccountExistsError):
        create_ceo(
            db_session,
            email="second@ziiv.example",
            password="another long password",
            totp_secret=pyotp.random_base32(),
            verified_counter=1,
        )

    # The database refuses a second account even if the check above is bypassed.
    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.execute(
            text(
                "INSERT INTO users (id, email, password_hash, totp_secret_encrypted) "
                "VALUES (gen_random_uuid(), 'x@y.example', 'h', 's')"
            )
        )


def test_short_passwords_are_refused() -> None:
    assert passwords.check_strength("short") is not None
    assert passwords.check_strength("long enough password") is None


def test_lock_expires_after_the_lockout_period(db_session: Session, ceo: Ceo) -> None:
    now = utcnow()
    for _ in range(5):
        authenticate(db_session, email=ceo.email, password="wrong", code="000000", now=now, ip=None)

    def attempt_at(moment_offset: timedelta) -> LoginOutcome:
        moment = now + moment_offset
        result = authenticate(
            db_session,
            email=ceo.email,
            password=ceo.password,
            code=ceo.totp.at(moment),
            now=moment,
            ip=None,
        )
        return result.outcome

    assert attempt_at(timedelta(minutes=14)) is LoginOutcome.LOCKED
    assert attempt_at(timedelta(minutes=16)) is LoginOutcome.OK


def test_sessions_end_when_idle_or_too_old(db_session: Session, ceo: Ceo) -> None:
    now = utcnow()
    token, _ = start_session(db_session, ceo.user, now=now, ip=None, user_agent=None)

    assert find_active_session(db_session, token, now=now + timedelta(minutes=119)) is not None
    assert find_active_session(db_session, token, now=now + timedelta(minutes=239)) is None

    # Activity keeps a session alive, but never past its maximum age of 12 hours.
    token, _ = start_session(db_session, ceo.user, now=now, ip=None, user_agent=None)
    for hour in range(1, 12):
        assert find_active_session(db_session, token, now=now + timedelta(hours=hour)) is not None
    assert find_active_session(db_session, token, now=now + timedelta(hours=12)) is None
