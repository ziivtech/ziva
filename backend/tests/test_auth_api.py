from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import AuditEntry
from app.auth.sessions import COOKIE_NAME
from tests.conftest import Ceo

WRONG_CREDENTIALS = "Email, password or code is incorrect."


def login(client: TestClient, ceo: Ceo, **overrides: str) -> Any:
    body = {"email": ceo.email, "password": ceo.password, "code": ceo.totp.now()} | overrides
    return client.post("/api/auth/login", json=body)


def audit_actions(db: Session) -> list[str]:
    return list(db.scalars(select(AuditEntry.action).order_by(AuditEntry.id)))


def failure_reasons(db: Session) -> list[str]:
    query = select(AuditEntry).where(AuditEntry.action == "auth.login_failed")
    entries = db.scalars(query.order_by(AuditEntry.id))
    return [entry.details["reason"] for entry in entries]


def test_sign_in_sets_a_protected_cookie_and_identifies_the_user(
    client: TestClient, ceo: Ceo, db_session: Session
) -> None:
    response = login(client, ceo)

    assert response.status_code == 200
    assert response.json() == {"email": ceo.email}
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert client.get("/api/auth/me").json() == {"email": ceo.email}
    assert "auth.login_succeeded" in audit_actions(db_session)


def test_email_is_not_case_sensitive(client: TestClient, ceo: Ceo) -> None:
    assert login(client, ceo, email=ceo.email.upper()).status_code == 200


def test_every_wrong_detail_gets_the_same_answer(
    client: TestClient, ceo: Ceo, db_session: Session
) -> None:
    attempts = [
        {"password": "wrong password here"},
        {"code": "000000" if ceo.totp.now() != "000000" else "111111"},
        {"email": "someone@else.example"},
    ]
    for overrides in attempts:
        response = login(client, ceo, **overrides)
        assert response.status_code == 401
        assert response.json() == {"detail": WRONG_CREDENTIALS}

    assert failure_reasons(db_session) == [
        "wrong_password",
        "wrong_or_reused_code",
        "unknown_account",
    ]


def test_a_code_works_only_once(client: TestClient, ceo: Ceo) -> None:
    code = ceo.totp.now()
    assert login(client, ceo, code=code).status_code == 200
    client.post("/api/auth/logout")

    response = login(client, ceo, code=code)

    assert response.status_code == 401


def test_account_locks_after_five_failures(
    client: TestClient, ceo: Ceo, db_session: Session
) -> None:
    for _ in range(5):
        assert login(client, ceo, password="wrong password here").status_code == 401

    response = login(client, ceo)

    assert response.status_code == 429
    assert "auth.account_locked" in audit_actions(db_session)


def test_requests_without_a_valid_session_are_refused(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.set(COOKIE_NAME, "made-up-token")
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert "max-age=0" in response.headers["set-cookie"].lower()  # stale cookie is cleared


def test_sign_out_ends_the_session(client: TestClient, ceo: Ceo, db_session: Session) -> None:
    login(client, ceo)
    token = client.cookies[COOKIE_NAME]

    assert client.post("/api/auth/logout").status_code == 204

    client.cookies.set(COOKIE_NAME, token)  # replaying the old cookie must not work
    assert client.get("/api/auth/me").status_code == 401
    assert "auth.logout" in audit_actions(db_session)


def test_requests_from_other_websites_are_refused(client: TestClient, ceo: Ceo) -> None:
    body = {"email": ceo.email, "password": ceo.password, "code": ceo.totp.now()}

    foreign = client.post("/api/auth/login", json=body, headers={"Origin": "https://evil.example"})
    assert foreign.status_code == 403

    client.headers.pop("Origin")
    assert client.post("/api/auth/login", json=body).status_code == 403


def test_malformed_input_is_rejected(client: TestClient, ceo: Ceo) -> None:
    assert login(client, ceo, code="12ab56").status_code == 422
    assert login(client, ceo, password="x" * 1000).status_code == 422
