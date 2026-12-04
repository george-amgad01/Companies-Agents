"""Core security helpers."""

from __future__ import annotations

from app.config.settings import get_settings


def require_secret_key() -> str:
    settings = get_settings()
    if not settings.secret_key or settings.secret_key == "dev-secret-change-me":
        if settings.flask_env == "production":
            raise RuntimeError("SECRET_KEY must be set in production")
    return settings.secret_key
