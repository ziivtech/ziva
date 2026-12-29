"""Starting and stopping DBOS, which runs ZIVA's durable workflows."""

from dbos import DBOS, DBOSConfig

from app.config import Settings

# DBOS resumes only workflows started by the same version. Left to itself it derives the
# version from the code, so any edit would leave interrupted work behind. Raise this only
# when a change to a workflow's steps means older interrupted runs must not resume.
WORKFLOW_VERSION = "1"


def launch_workflows(settings: Settings, *, system_database_url: str | None = None) -> None:
    """Start DBOS. Workflows that were running when the server stopped resume from here."""
    url = system_database_url or _system_database_url(settings)
    config: DBOSConfig = {
        "name": "ziva",
        "system_database_url": url,
        "application_version": WORKFLOW_VERSION,
    }
    DBOS(config=config)
    DBOS.launch()


def stop_workflows() -> None:
    DBOS.destroy()


def _system_database_url(settings: Settings) -> str:
    if settings.dbos_system_database_url is None:
        raise RuntimeError("DBOS_SYSTEM_DATABASE_URL is not set (see docker-compose.yml).")
    return settings.dbos_system_database_url.get_secret_value()
