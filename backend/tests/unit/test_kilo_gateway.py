"""Unit tests for KiloGatewayClient and health status reporting."""

from __future__ import annotations

import os
import sys
from unittest.mock import MagicMock, patch

import pytest
import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app import create_app
from app.config.settings import get_settings
from app.integrations.kilo_gateway import KiloGatewayClient, reset_kilo_client


@pytest.fixture(autouse=True)
def _clear_caches(monkeypatch):
    for var in (
        "KILO_GATEWAY_BASE_URL",
        "KILO_GATEWAY_API_KEY",
        "KILO_GATEWAY_MODEL",
        "KILO_GATEWAY_TIMEOUT_SECONDS",
    ):
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()
    reset_kilo_client()
    yield
    get_settings.cache_clear()
    reset_kilo_client()


def test_unconfigured_reports_exact_missing_variables():
    client = KiloGatewayClient()
    assert client.is_configured() is False
    res = client.chat([{"role": "user", "content": "hello"}])
    assert res["status"] == "not_configured"
    assert set(res["missing"]) == {
        "KILO_GATEWAY_BASE_URL",
        "KILO_GATEWAY_API_KEY",
        "KILO_GATEWAY_MODEL",
    }
    assert res["content"] is None


def test_missing_model_never_invents_default(monkeypatch):
    monkeypatch.setenv("KILO_GATEWAY_BASE_URL", "https://kilo.example.test/v1")
    monkeypatch.setenv("KILO_GATEWAY_API_KEY", "test-secret-key")
    get_settings.cache_clear()

    client = KiloGatewayClient()
    assert client.is_configured() is False
    res = client.chat([{"role": "user", "content": "hi"}])
    assert res["status"] == "not_configured"
    assert res["missing"] == ["KILO_GATEWAY_MODEL"]
    assert "KILO_GATEWAY_MODEL" in res["message"]


def test_configured_success_and_status_hides_api_key(monkeypatch):
    monkeypatch.setenv("KILO_GATEWAY_BASE_URL", "https://kilo.example.test/v1")
    monkeypatch.setenv("KILO_GATEWAY_API_KEY", "super-secret-value")
    monkeypatch.setenv("KILO_GATEWAY_MODEL", "kilo-test-model")
    get_settings.cache_clear()

    client = KiloGatewayClient()
    assert client.is_configured() is True
    st = client.status()
    assert st["configured"] is True
    assert "super-secret-value" not in str(st)

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": '{"ok": true}'}}]
    }

    with patch("app.integrations.kilo_gateway.requests.post", return_value=mock_resp) as post_mock:
        res = client.chat(
            [{"role": "user", "content": "hello"}],
            response_format={"type": "json_object"},
        )
    assert res["status"] == "success"
    assert res["content"] == '{"ok": true}'
    assert res["model"] == "kilo-test-model"
    sent_payload = post_mock.call_args.kwargs["json"]
    assert sent_payload["response_format"] == {"type": "json_object"}


def test_response_format_fallback_when_rejected_with_400(monkeypatch):
    monkeypatch.setenv("KILO_GATEWAY_BASE_URL", "https://kilo.example.test/v1")
    monkeypatch.setenv("KILO_GATEWAY_API_KEY", "secret")
    monkeypatch.setenv("KILO_GATEWAY_MODEL", "kilo-test-model")
    get_settings.cache_clear()

    resp_400 = MagicMock(status_code=400)
    resp_200 = MagicMock(status_code=200)
    resp_200.json.return_value = {"choices": [{"message": {"content": "ok"}}]}

    client = KiloGatewayClient()
    with patch(
        "app.integrations.kilo_gateway.requests.post",
        side_effect=[resp_400, resp_200],
    ) as post_mock:
        res = client.chat(
            [{"role": "user", "content": "hello"}],
            response_format={"type": "json_object"},
        )

    assert res["status"] == "success"
    assert res["content"] == "ok"
    assert post_mock.call_count == 2
    assert "response_format" in post_mock.call_args_list[0].kwargs["json"]
    assert "response_format" not in post_mock.call_args_list[1].kwargs["json"]


def test_timeout_rate_limit_unavailable_and_malformed_responses(monkeypatch):
    monkeypatch.setenv("KILO_GATEWAY_BASE_URL", "https://kilo.example.test/v1")
    monkeypatch.setenv("KILO_GATEWAY_API_KEY", "secret")
    monkeypatch.setenv("KILO_GATEWAY_MODEL", "kilo-test-model")
    get_settings.cache_clear()

    client = KiloGatewayClient()

    with patch(
        "app.integrations.kilo_gateway.requests.post",
        side_effect=requests.exceptions.Timeout(),
    ):
        assert client.chat([{"role": "user", "content": "x"}])["status"] == "timeout"

    resp_429 = MagicMock(status_code=429, headers={"Retry-After": "12"})
    with patch("app.integrations.kilo_gateway.requests.post", return_value=resp_429):
        res_429 = client.chat([{"role": "user", "content": "x"}])
        assert res_429["status"] == "rate_limited"
        assert res_429["retry_after"] == "12"

    with patch(
        "app.integrations.kilo_gateway.requests.post",
        side_effect=requests.exceptions.ConnectionError(),
    ):
        assert client.chat([{"role": "user", "content": "x"}])["status"] == "unavailable"

    resp_503 = MagicMock(status_code=503)
    with patch("app.integrations.kilo_gateway.requests.post", return_value=resp_503):
        assert client.chat([{"role": "user", "content": "x"}])["status"] == "unavailable"

    resp_bad_json = MagicMock(status_code=200)
    resp_bad_json.json.side_effect = ValueError("not json")
    with patch("app.integrations.kilo_gateway.requests.post", return_value=resp_bad_json):
        assert client.chat([{"role": "user", "content": "x"}])["status"] == "error"

    resp_empty_choices = MagicMock(status_code=200)
    resp_empty_choices.json.return_value = {"choices": []}
    with patch("app.integrations.kilo_gateway.requests.post", return_value=resp_empty_choices):
        assert client.chat([{"role": "user", "content": "x"}])["status"] == "error"


def test_health_endpoint_reports_kilo_status_without_secrets(monkeypatch):
    app = create_app()
    resp_off = app.test_client().get("/api/health")
    assert resp_off.status_code == 200
    assert resp_off.get_json()["kilo_gateway"] == "not_configured"

    monkeypatch.setenv("KILO_GATEWAY_BASE_URL", "https://kilo.example.test/v1")
    monkeypatch.setenv("KILO_GATEWAY_API_KEY", "secret-key-no-leak")
    monkeypatch.setenv("KILO_GATEWAY_MODEL", "kilo-test-model")
    get_settings.cache_clear()
    reset_kilo_client()

    resp_on = app.test_client().get("/api/health")
    assert resp_on.status_code == 200
    body = resp_on.get_json()
    assert body["kilo_gateway"] == "configured"
    assert "secret-key-no-leak" not in str(body)
