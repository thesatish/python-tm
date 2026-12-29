"""Application configuration loaded from environment variables and .env file."""

import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated runtime settings for the Task Management API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application metadata
    app_name: str = Field(default="Task Management API", min_length=1, max_length=120)
    app_version: str = Field(default="1.0.0", min_length=1, max_length=32)
    environment: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    api_v1_prefix: str = Field(default="/api/v1", pattern=r"^/[a-zA-Z0-9/_-]*$")

    # Server
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)

    # MongoDB
    mongodb_uri: str = Field(
        default="mongodb://localhost:27017",
        min_length=1,
        description="MongoDB connection URI (mongodb:// or mongodb+srv://).",
    )
    mongodb_db_name: str = Field(
        default="task_management_db",
        min_length=1,
        max_length=63,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )
    mongodb_min_pool_size: int = Field(default=1, ge=0, le=100)
    mongodb_max_pool_size: int = Field(default=20, ge=1, le=500)
    mongodb_timeout_ms: int = Field(default=5000, ge=500, le=60000)

    # Security / JWT
    jwt_secret_key: str = Field(
        default="dev-only-insecure-secret-key-change-me-in-production-32chars",
        min_length=32,
        description="Secret key used to sign JWT tokens (minimum 32 characters).",
    )
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    bcrypt_rounds: int = Field(default=12, ge=4, le=16)

    # CORS
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:4200",
            "http://localhost:5173",
            "http://localhost:8000",
        ]
    )

    # Pagination
    default_page_size: int = Field(default=20, ge=1, le=100)
    max_page_size: int = Field(default=100, ge=1, le=500)

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # File uploads (avatars)
    upload_dir: str = Field(default="uploads/avatars", min_length=1)
    max_avatar_size_mb: int = Field(default=2, ge=1, le=20)

    @field_validator("mongodb_uri")
    @classmethod
    def validate_mongodb_uri(cls, value: str) -> str:
        if not value.startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("MONGODB_URI must start with 'mongodb://' or 'mongodb+srv://'.")
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON value must be a list of strings.")
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.mongodb_max_pool_size < self.mongodb_min_pool_size:
            raise ValueError("MONGODB_MAX_POOL_SIZE must be >= MONGODB_MIN_POOL_SIZE.")
        if self.default_page_size > self.max_page_size:
            raise ValueError("DEFAULT_PAGE_SIZE must be <= MAX_PAGE_SIZE.")
        if self.environment == "production":
            insecure_markers = ("dev-only", "CHANGE_ME")
            if any(marker in self.jwt_secret_key for marker in insecure_markers):
                raise ValueError(
                    "JWT_SECRET_KEY must be replaced with a strong random secret in production."
                )
            if self.debug:
                raise ValueError("DEBUG must be false in production.")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
