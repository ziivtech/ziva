"""Application settings, read from environment variables (see .env.example)."""

from functools import lru_cache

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

    @property
    def allowed_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
