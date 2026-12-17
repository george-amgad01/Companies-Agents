"""Kilo Gateway integration client.

Centralized AI integration layer used by all agents. Reads configuration
from environment variables. Reports not_configured when credentials or model
selection are absent instead of pretending the LLM is available.
"""

from __future__ import annotations

from typing import Any, Optional
import time

try:
    import requests  # type: ignore
except ImportError:  # pragma: no cover
    requests = None

from app.config.settings import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _extract_content_from_response(data: Any) -> Optional[str]:
    """Safely extract text content from a normalized Kilo Gateway JSON payload."""
    if not isinstance(data, dict):
        return None
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            message = first.get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                return message["content"]
            if isinstance(first.get("text"), str):
                return first["text"]
    if isinstance(data.get("content"), str):
        return data["content"]
    if isinstance(data.get("text"), str):
        return data["text"]
    return None


class KiloGatewayClient:
    """Client for the Kilo Gateway — the exclusive LLM gateway."""

    def __init__(self) -> None:
        settings = get_settings()
        gw = settings.kilo_gateway
        self.base_url = (gw.base_url or "").strip() or None
        self.api_key = (gw.api_key or "").strip() or None
        self.model = (gw.model or "").strip() or None
        self.timeout_seconds = gw.timeout_seconds
        self.configured = bool(gw.configured and self.base_url and self.api_key)

    def missing_configuration(self, model: Optional[str] = None) -> list[str]:
        """Return exact environment variable names missing for a chat request."""
        missing: list[str] = []
        if not self.base_url:
            missing.append("KILO_GATEWAY_BASE_URL")
        if not self.api_key:
            missing.append("KILO_GATEWAY_API_KEY")
        if not (model or self.model):
            missing.append("KILO_GATEWAY_MODEL")
        return missing

    def is_configured(self, require_model: bool = True) -> bool:
        if not (self.configured and self.base_url and self.api_key):
            return False
        if require_model and not self.model:
            return False
        return True

    def chat(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Send a chat completion request to Kilo Gateway.

        Returns a normalized response dict with distinct statuses:
        ``success``, ``not_configured``, ``timeout``, ``rate_limited``,
        ``unavailable``, or ``error``. Never exposes credentials or raw prompts
        in logs or error payloads.
        """
        missing = self.missing_configuration(model=model)
        if missing:
            return {
                "status": "not_configured",
                "provider": "kilo_gateway",
                "missing": missing,
                "message": (
                    "Kilo Gateway configuration is incomplete. Missing: "
                    + ", ".join(missing)
                ),
                "content": None,
            }

        if requests is None:
            return {
                "status": "unavailable",
                "provider": "kilo_gateway",
                "message": "requests library is not installed.",
                "content": None,
            }

        selected_model = (model or self.model or "").strip()
        url = f"{self.base_url.rstrip('/')}/chat/completions"  # type: ignore[union-attr]
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": selected_model,
            "messages": messages,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if response_format is not None:
            payload["response_format"] = response_format

        return self._send_request(url, headers, payload, selected_model)

    def _send_request(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        selected_model: str,
        allow_format_fallback: bool = True,
    ) -> dict[str, Any]:
        try:
            start = time.time()
            resp = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.timeout_seconds,
            )
            elapsed = (time.time() - start) * 1000

            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After") if getattr(resp, "headers", None) else None
                logger.warning("Kilo Gateway rate limit reached (HTTP 429)")
                return {
                    "status": "rate_limited",
                    "provider": "kilo_gateway",
                    "http_status": 429,
                    "retry_after": retry_after,
                    "message": "Kilo Gateway rate limit reached (HTTP 429).",
                    "content": None,
                }

            # If a model/gateway rejects response_format, retry once without it.
            if (
                allow_format_fallback
                and "response_format" in payload
                and resp.status_code in (400, 422)
            ):
                fallback_payload = {k: v for k, v in payload.items() if k != "response_format"}
                logger.info("Kilo Gateway rejected response_format; retrying without it")
                return self._send_request(
                    url,
                    headers,
                    fallback_payload,
                    selected_model,
                    allow_format_fallback=False,
                )

            if resp.status_code >= 500:
                logger.warning("Kilo Gateway unavailable (HTTP %d)", resp.status_code)
                return {
                    "status": "unavailable",
                    "provider": "kilo_gateway",
                    "http_status": resp.status_code,
                    "message": f"Kilo Gateway service unavailable (HTTP {resp.status_code}).",
                    "content": None,
                }

            if resp.status_code >= 400:
                logger.warning("Kilo Gateway rejected request (HTTP %d)", resp.status_code)
                return {
                    "status": "error",
                    "provider": "kilo_gateway",
                    "http_status": resp.status_code,
                    "message": f"Kilo Gateway request error (HTTP {resp.status_code}).",
                    "content": None,
                }

            try:
                data = resp.json()
            except ValueError:
                logger.warning("Kilo Gateway returned non-JSON response")
                return {
                    "status": "error",
                    "provider": "kilo_gateway",
                    "message": "Kilo Gateway returned invalid JSON.",
                    "content": None,
                }

            content = _extract_content_from_response(data)
            if content is None:
                return {
                    "status": "error",
                    "provider": "kilo_gateway",
                    "message": "Kilo Gateway response contained no message content.",
                    "content": None,
                }

            return {
                "status": "success",
                "provider": "kilo_gateway",
                "model": selected_model,
                "content": content,
                "latency_ms": round(elapsed, 2),
            }
        except requests.exceptions.Timeout:
            logger.warning("Kilo Gateway request timed out after %ss", self.timeout_seconds)
            return {
                "status": "timeout",
                "provider": "kilo_gateway",
                "message": f"Kilo Gateway request timed out after {self.timeout_seconds}s.",
                "content": None,
            }
        except requests.exceptions.ConnectionError:
            logger.warning("Kilo Gateway connection failed")
            return {
                "status": "unavailable",
                "provider": "kilo_gateway",
                "message": "Kilo Gateway service is unreachable.",
                "content": None,
            }
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Kilo Gateway request failed (%s)", type(exc).__name__)
            return {
                "status": "error",
                "provider": "kilo_gateway",
                "message": f"Kilo Gateway error ({type(exc).__name__}).",
                "content": None,
            }

    def status(self) -> dict[str, Any]:
        missing = self.missing_configuration()
        return {
            "provider": "kilo_gateway",
            "configured": self.is_configured(),
            "missing": missing,
            "base_url_configured": bool(self.base_url),
            "model": self.model,
            "timeout_seconds": self.timeout_seconds,
        }


_client: Optional[KiloGatewayClient] = None


def get_kilo_client() -> KiloGatewayClient:
    global _client
    if _client is None:
        _client = KiloGatewayClient()
    return _client


def reset_kilo_client() -> None:
    """Reset cached Kilo Gateway client singleton (useful in tests)."""
    global _client
    _client = None
