"""ZIVA backend entry point."""

from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from app.auth.router import router as auth_router
from app.config import Settings, get_settings
from app.projects.router import router as projects_router
from app.security import require_same_origin

app = FastAPI(title="ZIVA", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.middleware("http")(require_same_origin)
app.include_router(auth_router)
app.include_router(projects_router)


@app.get("/api/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> JSONResponse:
    """Report whether the API is up and can reach the database."""
    try:
        with psycopg.connect(settings.database_url.get_secret_value(), connect_timeout=3) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        return JSONResponse({"status": "degraded", "database": "unreachable"}, status_code=503)
    return JSONResponse({"status": "ok", "database": "ok"})
