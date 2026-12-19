from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_timezone: str = "Asia/Kolkata"
    database_url: str = Field(repr=False)
    auth_session_ttl_minutes: int = Field(default=480, ge=1, le=10080)
    auth_cookie_secure: bool = True
    hospital_name: str = Field(default="INBA Hospital", min_length=1, max_length=160)
    hospital_address: str = Field(default="", max_length=500)

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        try:
            url = make_url(value)
        except ArgumentError:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL URL") from None

        if (
            url.drivername != "postgresql+psycopg"
            or not url.host
            or not url.database
        ):
            raise ValueError(
                "DATABASE_URL must use postgresql+psycopg and include a host and database"
            )
        return value

    @field_validator("app_timezone")
    @classmethod
    def validate_app_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("APP_TIMEZONE must be a valid IANA timezone") from None
        return value

    @model_validator(mode="after")
    def require_secure_auth_cookie_in_production(self) -> Settings:
        if self.app_env == "production" and not self.auth_cookie_secure:
            raise ValueError("AUTH_COOKIE_SECURE must be enabled in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
