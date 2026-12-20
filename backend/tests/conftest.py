"""Shared pytest fixtures.

Prevents any test (unit, integration, orchestration) from accidentally
reaching the live Kilo Gateway or using the developer's local credential
file. Tests that explicitly exercise Live Kilo access use the
``@pytest.mark.live_kilo`` marker and are only collected in the dedicated
live suite.
"""

from __future__ import annotations

import pytest

_KILO_ENV = (
    "KILO_GATEWAY_BASE_URL",
    "KILO_GATEWAY_API_KEY",
    "KILO_GATEWAY_MODEL",
    "KILO_GATEWAY_TIMEOUT_SECONDS",
)


@pytest.fixture(autouse=True)
def _isolate_kilo_credentials(request, monkeypatch):
    if request.node.get_closest_marker("live_kilo"):
        # Live smoke tests manage their own credentials and are opt-in.
        yield
        return
    for name in _KILO_ENV:
        monkeypatch.delenv(name, raising=False)
    from app.integrations.kilo_gateway import reset_kilo_client

    reset_kilo_client()
    yield
    reset_kilo_client()
