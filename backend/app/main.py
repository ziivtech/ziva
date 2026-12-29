"""ZIVA backend entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from app.activity.router import router as activity_router
from app.approvals.router import router as approvals_router
from app.auth.router import router as auth_router
from app.chat.router import router as chat_router
from app.config import Settings, get_settings
from app.orchestration.durable import launch_workflows, stop_workflows
from app.planning.router import router as planning_router
from app.planning.workflow import start_unstarted_planning
from app.projects.router import router as projects_router
from app.security import require_same_origin
from app.work.workflow import start_unstarted_work


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    launch_workflows(get_settings())
    await start_unstarted_planning()
    await start_unstarted_work()
    try:
        yield
    finally:
        stop_workflows()


app = FastAPI(
    title="ZIVA",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)
app.middleware("http")(require_same_origin)
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(chat_router)
app.include_router(planning_router)
app.include_router(approvals_router)
app.include_router(activity_router)


@app.get("/api/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> JSONResponse:
    """Report whether the API is up and can reach the database."""
    try:
        with psycopg.connect(settings.database_url.get_secret_value(), connect_timeout=3) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        return JSONResponse({"status": "degraded", "database": "unreachable"}, status_code=503)
    return JSONResponse({"status": "ok", "database": "ok"})
