"""Test setup: every test runs against the separate test database, never the app database."""

import os

from cryptography.fernet import Fernet

if "TEST_DATABASE_URL" not in os.environ:
    raise RuntimeError("TEST_DATABASE_URL is not set. Run tests with docker compose (see README).")
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["TOTP_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["ALLOWED_ORIGINS"] = "http://localhost:3000"
os.environ["SESSION_COOKIE_SECURE"] = "false"

from collections.abc import Callable, Iterator  # noqa: E402
from contextlib import nullcontext  # noqa: E402
from dataclasses import dataclass  # noqa: E402

import pyotp  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from dbos import DBOS  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic_ai import models  # noqa: E402
from pydantic_ai.models import Model  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.auth.models import User  # noqa: E402
from app.auth.service import create_ceo  # noqa: E402
from app.clock import utcnow  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import get_engine, get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.orchestration.durable import launch_workflows, stop_workflows  # noqa: E402
from app.orchestration.runtime import Runtime, override_runtime  # noqa: E402

# Tests never call a real model: any request to a provider fails instead of costing money.
models.ALLOW_MODEL_REQUESTS = False

ALEMBIC_INI = os.path.join(os.path.dirname(__file__), "..", "alembic.ini")
APP_ORIGIN = "http://localhost:3000"


def alembic_config() -> Config:
    return Config(ALEMBIC_INI)


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    """Start from an empty schema and apply every migration once per test run."""
    with get_engine().begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(), "head")


@pytest.fixture
def db_session() -> Iterator[Session]:
    """A session whose work is rolled back after the test, leaving the database clean."""
    connection = get_engine().connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """An API client that shares the test's rolled-back session and sends the app's Origin."""
    app.dependency_overrides[get_session] = lambda: db_session
    try:
        yield TestClient(app, headers={"Origin": APP_ORIGIN})
    finally:
        app.dependency_overrides.clear()


@dataclass(frozen=True)
class Ceo:
    user: User
    email: str
    password: str
    totp: pyotp.TOTP


@pytest.fixture
def ceo(db_session: Session) -> Ceo:
    """The CEO account, with the authenticator confirmed one time step in the past."""
    email, password, secret = "ceo@ziiv.example", "correct horse battery", pyotp.random_base32()
    authenticator = pyotp.TOTP(secret)
    previous_step = authenticator.timecode(utcnow()) - 2
    user = create_ceo(
        db_session,
        email=email,
        password=password,
        totp_secret=secret,
        verified_counter=previous_step,
    )
    return Ceo(user=user, email=email, password=password, totp=authenticator)


@pytest.fixture
def signed_in(client: TestClient, ceo: Ceo) -> TestClient:
    """The API client, signed in as the CEO."""
    body = {"email": ceo.email, "password": ceo.password, "code": ceo.totp.now()}
    response = client.post("/api/auth/login", json=body)
    assert response.status_code == 200, response.text
    return client


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def workflow_engine() -> Iterator[None]:
    """DBOS, on its own test system database, emptied once per test run."""
    system_database_url = os.environ["TEST_DATABASE_URL"] + "_dbos"
    DBOS.destroy()
    DBOS.reset_system_database(system_database_url=system_database_url)
    launch_workflows(get_settings(), system_database_url=system_database_url)
    try:
        yield
    finally:
        stop_workflows()


@pytest.fixture
def background(db_session: Session) -> Iterator[Callable[[Model | Exception], None]]:
    """Run durable workflows in the test session. Call it with the model they should use."""

    def use(model: Model | Exception) -> None:
        def build() -> Model:
            if isinstance(model, Exception):
                raise model
            return model

        override_runtime(
            Runtime(sessions=lambda: nullcontext(db_session), model=build, settings=get_settings())
        )

    try:
        yield use
    finally:
        override_runtime(None)
