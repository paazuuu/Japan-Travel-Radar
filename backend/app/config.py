from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"

    database_url: str = "postgresql://travel:CHANGE_ME@postgres:5432/japan_travel"

    ai_api_key: str = ""
    ai_model: str = "claude-opus-5"
    maps_api_key: str = ""

    secret_key: str = "CHANGE_ME"
    admin_api_key: str = ""  # required to call /admin endpoints

    frontend_url: str = "http://localhost:3000"
    backend_url: str = "http://localhost:8000"


def is_placeholder(value: str) -> bool:
    """True for a secret that is unset or still the published .env.example value."""
    return not value or value.startswith("CHANGE_ME")


@lru_cache
def get_settings() -> Settings:
    return Settings()
