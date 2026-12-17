"""Regression tests for centralized env loading and production secret enforcement."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


def test_settings_module_loads_dotenv_centrally():
    """A fresh process importing only settings must see backend/.env values."""
    backend = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    env_path = os.path.join(backend, ".env")
    if os.path.exists(env_path):
        pytest.skip("A real .env exists; refusing to overwrite it during tests")

    code = (
        "import sys; sys.path.insert(0, r'"
        + backend
        + "'); from app.config.settings import get_settings; "
        "import os; print(os.getenv('AUDIT_DOTENV_PROBE'))"
    )
    try:
        with open(env_path, "w", encoding="utf-8") as handle:
            handle.write("AUDIT_DOTENV_PROBE=loaded_from_dotenv\n")
        output = subprocess.check_output(
            [sys.executable, "-c", code], cwd=backend, text=True
        )
        assert output.strip() == "loaded_from_dotenv"
    finally:
        if os.path.exists(env_path):
            os.remove(env_path)


def test_production_refuses_default_secret_key(monkeypatch):
    from app import create_app
    from app.config.settings import get_settings

    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            create_app()
    finally:
        get_settings.cache_clear()


def test_production_accepts_explicit_secret_key(monkeypatch):
    from app import create_app
    from app.config.settings import get_settings

    class FakeRepository:
        def init_schema(self):
            return None

    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "audit-test-secret")
    get_settings.cache_clear()
    monkeypatch.setattr(
        "app.orchestration.orchestrator.get_orchestrator", lambda: object()
    )
    monkeypatch.setattr(
        "app.repositories.email_repository.get_email_repository",
        lambda: FakeRepository(),
    )
    monkeypatch.setattr(
        "app.repositories.meeting_repository.get_meeting_repository",
        lambda: FakeRepository(),
    )
    try:
        app = create_app()
        assert app.config["SECRET_KEY"] == "audit-test-secret"
    finally:
        get_settings.cache_clear()
