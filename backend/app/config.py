"""Application settings, read from environment variables (see .env.example)."""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    app_env: str = "development"
    database_url: SecretStr
    dbos_system_database_url: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None

    # Sign-in
    totp_encryption_key: SecretStr | None = None
    allowed_origins: str = "http://localhost:3000"
    session_cookie_secure: bool = True
    session_idle_minutes: int = 120
    session_max_hours: int = 12
    login_max_failures: int = 5
    login_lockout_minutes: int = 15

    # Agents
    agents_dir: Path = Path("/agents")
    agent_model: str = "claude-opus-5-6"
    agent_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    # Reads the web pages a search finds and lists the sources; the agents still think and write
    # with agent_model. Reading pages is most of a search's cost.
    search_model: str = "claude-haiku-5-5"

    # Spending limits in US dollars, enforced before and during every agent run
    budget_task_usd: Decimal = Decimal("0.50")
    budget_objective_usd: Decimal = Decimal("5.00")
    budget_month_usd: Decimal = Decimal("30.00")

    # Limits on one agent run
    run_max_requests: int = 10
    run_max_tool_calls: int = 20
    run_timeout_seconds: float = 300
    run_max_output_tokens: int = 16_000

    @property
    def allowed_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
