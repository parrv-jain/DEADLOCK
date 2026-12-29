from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import AnyHttpUrl, Field, SecretStr, TypeAdapter, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError

BACKEND_DIR = Path(__file__).resolve().parent.parent
RULES_DIR = BACKEND_DIR.parent / "rules"
DOCS_DIR = BACKEND_DIR.parent / "docs"
SCENARIOS_DIR = BACKEND_DIR / "scenarios"
TEST_SCENARIOS_DIR = BACKEND_DIR / "tests" / "fixtures" / "rules"


class Settings(BaseSettings):
    # A rejected value may be a password or a key, so error messages leave it out.
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", extra="ignore", hide_input_in_errors=True
    )

    # Planning works without a database. SecretStr, because the address contains the password.
    database_url: SecretStr | None = None
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_max_overflow: int = Field(default=5, ge=0, le=50)
    database_pool_timeout_seconds: int = Field(default=5, ge=1, le=60)
    database_connect_timeout_seconds: int = Field(default=3, ge=1, le=60)
    database_statement_timeout_seconds: int = Field(default=10, ge=1, le=300)
    pg_home: Path | None = None  # Holds pgsql/bin. Only for backups and the scripts.
    rule_max_age_days: int = Field(default=90, ge=0)
    solver_time_limit_seconds: float = Field(default=10, gt=0)
    max_concurrent_plans: int = Field(default=2, ge=1)
    max_request_bytes: int = Field(default=65_536, ge=1_024)
    # For each network address and each server process. Several people can share one address.
    reads_per_minute: int = Field(default=300, ge=1)
    plans_per_minute: int = Field(default=60, ge=1)
    changes_per_hour: int = Field(default=300, ge=1)
    # How many of our own proxies add an entry to X-Forwarded-For. Too high, and visitors can
    # invent their address. 0 ignores the header.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)
    # AI help. Everything else works without it. SecretStr keeps the key out of logs and errors.
    ai_enabled: bool = True
    # Real people may only be described once the provider's terms and billing have been reviewed.
    ai_real_cases: bool = False
    gemini_api_key: SecretStr | None = None
    gemini_model: str = ""
    ai_timeout_seconds: float = Field(default=30, gt=0, le=120)
    ai_max_attempts: int = Field(default=3, ge=1, le=4)
    ai_max_description_characters: int = Field(default=2_000, ge=100, le=10_000)
    ai_requests_per_minute: int = Field(default=10, ge=1)
    ai_max_concurrent: int = Field(default=2, ge=1)
    ai_requests_per_client_minute: int = Field(default=5, ge=1)
    ai_requests_per_client_day: int = Field(default=50, ge=1)
    # NoDecode: a comma-separated list instead of JSON.
    cors_origins: Annotated[tuple[str, ...], NoDecode] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )

    # Saved cases. The time counts from the last use, and is shown to the user.
    session_retention_days: int = Field(default=30, ge=1, le=365)
    sessions_per_browser: int = Field(default=20, ge=1, le=200)
    # 0: never by itself. Then run `python -m app.cleanup_sessions` once a day.
    cleanup_every_hours: int = Field(default=0, ge=0, le=168)

    @property
    def uses_local_site(self) -> bool:
        """Whether the website runs on this computer without HTTPS. Anything else needs HTTPS."""
        local = ("http://localhost", "http://127.0.0.1", "http://[::1]")
        return bool(self.cors_origins) and all(
            origin.rpartition(":")[0] in local or origin in local for origin in self.cors_origins
        )

    @field_validator("database_url")
    @classmethod
    def _postgresql_only(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value().strip():
            return None
        try:
            url = make_url(value.get_secret_value())
        except (ArgumentError, ValueError):
            raise ValueError("not a database address") from None
        if url.drivername != "postgresql+psycopg" or not url.database:
            raise ValueError("use postgresql+psycopg://user:password@host:port/database")
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(part.strip() for part in value.split(",") if part.strip())
        return value

    @field_validator("cors_origins")
    @classmethod
    def _exact_origins(cls, origins: tuple[str, ...]) -> tuple[str, ...]:
        """Browsers send exactly scheme://host[:port], so anything else would never match."""
        for origin in origins:
            url = TypeAdapter(AnyHttpUrl).validate_python(origin)
            if str(url).rstrip("/") != origin or (url.path or "/") != "/":
                raise ValueError(f"{origin}: use scheme://host[:port], without a path or slash")
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
