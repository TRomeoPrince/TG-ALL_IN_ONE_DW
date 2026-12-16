"""Environment-backed application settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    bot_token: str = Field(min_length=1)
    max_file_size_mb: int = Field(default=2000, ge=1)
    bot_api_url: str | None = None
    cookies_path: Path | None = None
    download_dir: Path = Path("downloads")

    @field_validator("bot_api_url", mode="before")
    @classmethod
    def empty_bot_api_url_is_unset(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip().rstrip("/")
            return cleaned or None
        return value

    @field_validator("cookies_path", mode="before")
    @classmethod
    def empty_cookies_path_is_unset(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def max_file_size_bytes(self) -> int:
        """Return the configured decimal-megabyte limit in bytes."""
        return self.max_file_size_mb * 1_000_000


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached application settings."""
    return Settings()
