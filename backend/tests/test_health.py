from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings, get_settings
from app.main import app


def test_health_ok_when_database_reachable() -> None:
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_503_when_database_unreachable() -> None:
    bad = Settings(database_url=SecretStr("postgresql://nobody:wrong@127.0.0.1:1/none"))
    app.dependency_overrides[get_settings] = lambda: bad
    try:
        response = TestClient(app).get("/api/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unreachable"}
