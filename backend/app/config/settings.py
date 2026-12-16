"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Load environment variables from the backend .env file
load_dotenv()


class DatabaseSettings(BaseModel):
    database_url: str = Field(
        default="postgresql+psycopg2://company_agent:company_agent@localhost:5432/company_agent",
        description="PostgreSQL connection URL",
    )


class RedisSettings(BaseModel):
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
    )
    redis_enabled: bool = Field(
        default=True,
        description="Whether Redis is required",
    )


class KiloGatewaySettings(BaseModel):
    base_url: Optional[str] = Field(
        default=None,
        description="Kilo Gateway base URL",
    )
    api_key: Optional[str] = Field(
        default=None,
        description="Kilo Gateway API key",
    )
    model: Optional[str] = Field(
        default=None,
        description="Default model name",
    )
    timeout_seconds: int = Field(
        default=30,
        description="Request timeout in seconds",
    )
    configured: bool = Field(
        default=False,
        description="Whether Kilo Gateway credentials are present",
    )


class AppSettings(BaseModel):
    flask_env: str = Field(
        default="development",
        description="Flask environment",
    )
    flask_debug: bool = Field(
        default=True,
        description="Flask debug mode",
    )
    secret_key: str = Field(
        default="dev-secret-change-me",
        description="Flask secret key",
    )
    backend_host: str = Field(
        default="0.0.0.0",
        description="Flask bind host",
    )
    backend_port: int = Field(
        default=5000,
        description="Flask port",
    )
    api_base_url: str = Field(
        default="http://localhost:5000",
        description="Public API base URL",
    )
    frontend_url: str = Field(
        default="http://localhost:5173",
        description="Frontend URL",
    )

    database: DatabaseSettings = Field(
        default_factory=DatabaseSettings
    )
    redis: RedisSettings = Field(
        default_factory=RedisSettings
    )
    kilo_gateway: KiloGatewaySettings = Field(
        default_factory=KiloGatewaySettings
    )

    @classmethod
    def from_env(cls) -> "AppSettings":
        kilo = KiloGatewaySettings(
            base_url=os.getenv("KILO_GATEWAY_BASE_URL"),
            api_key=os.getenv("KILO_GATEWAY_API_KEY"),
            model=os.getenv("KILO_GATEWAY_MODEL"),
            timeout_seconds=int(
                os.getenv("KILO_GATEWAY_TIMEOUT_SECONDS", "30")
            ),
        )

        kilo.configured = bool(
            kilo.base_url and kilo.api_key and kilo.model
        )

        return cls(
            flask_env=os.getenv("FLASK_ENV", "development"),
            flask_debug=os.getenv(
                "FLASK_DEBUG", "true"
            ).lower() == "true",
            secret_key=os.getenv(
                "SECRET_KEY", "dev-secret-change-me"
            ),
            backend_host=os.getenv(
                "BACKEND_HOST", "0.0.0.0"
            ),
            backend_port=int(
                os.getenv("BACKEND_PORT", "5000")
            ),
            api_base_url=os.getenv(
                "API_BASE_URL", "http://localhost:5000"
            ),
            frontend_url=os.getenv(
                "FRONTEND_URL", "http://localhost:5173"
            ),
            database=DatabaseSettings(
                database_url=os.getenv(
                    "DATABASE_URL",
                    "postgresql+psycopg2://company_agent:company_agent@localhost:5432/company_agent",
                )
            ),
            redis=RedisSettings(
                redis_url=os.getenv(
                    "REDIS_URL", "redis://localhost:6379/0"
                ),
                redis_enabled=os.getenv(
                    "REDIS_ENABLED", "true"
                ).lower() == "true",
            ),
            kilo_gateway=kilo,
        )


@lru_cache()
def get_settings() -> AppSettings:
    """Return cached application settings loaded from environment."""
    return AppSettings.from_env()