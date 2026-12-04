"""Kilo Gateway integration client.

Centralized AI integration layer used by all agents. Reads configuration
from environment variables. Reports not_configured when credentials are
absent instead of pretending the LLM is available.
"""

from __future__ import annotations

from typing import Any, Optional
import logging
import time

try:
    import requests  # type: ignore
except ImportError:  # pragma: no cover
    requests = None

from app.config.settings import get_settings
from app.core.logging import get_logger
from app.core.exceptions import IntegrationUnavailableError, ConfigurationError

logger = get_logger(__name__)


class KiloGatewayClient:
    """Client for the Kilo Gateway — the exclusive LLM gateway."""

    def __init__(self) -> None:
        settings = get_settings()
        gw = settings.kilo_gateway
        self.base_url = gw.base_url
        self.api_key = gw.api_key
        self.model = gw.model
        self.timeout_seconds = gw.timeout_seconds
        self.configured = gw.configured

    def is_configured(self) -> bool:
        return self.configured and bool(self.base_url) and bool(self.api_key)

    def chat(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> dict[str, Any]:
        """Send a chat completion request to Kilo Gateway.

        Returns a normalized response dict. When the gateway is not
        configured, returns not_configured status rather than raising.
        """
        if not self.is_configured():
            return {
                "status": "not_configured",
                "provider": "kilo_gateway",
                "message": "Kilo Gateway credentials are not configured.",
                "content": None,
            }

        if requests is None:
            return {
                "status": "unavailable",
                "provider": "kilo_gateway",
                "message": "requests library is not installed.",
                "content": None,
            }

        url = f"{self.base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": model or self.model or "default",
            "messages": messages,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        try:
            start = time.time()
            resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout_seconds)
            elapsed = (time.time() - start) * 1000
            resp.raise_for_status()
            data = resp.json()
            # Normalize response; exact Kilo Gateway shape to be confirmed
            # against provider documentation once credentials are available.
            content = (
                data.get("choices", [{}])[0].get("message", {}).get("content")
                or data.get("content")
                or data.get("text")
            )
            return {
                "status": "success",
                "provider": "kilo_gateway",
                "model": payload["model"],
                "content": content,
                "raw": data,
                "latency_ms": round(elapsed, 2),
            }
        except Exception as exc:  # pragma: no cover - network defensive
            logger.exception("Kilo Gateway request failed")
            return {
                "status": "error",
                "provider": "kilo_gateway",
                "message": str(exc),
                "content": None,
            }

    def status(self) -> dict[str, Any]:
        return {
            "provider": "kilo_gateway",
            "configured": self.is_configured(),
            "base_url": self.base_url,
            "model": self.model,
        }


_client: Optional[KiloGatewayClient] = None


def get_kilo_client() -> KiloGatewayClient:
    global _client
    if _client is None:
        _client = KiloGatewayClient()
    return _client
