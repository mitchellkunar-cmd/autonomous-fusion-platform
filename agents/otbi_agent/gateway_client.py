"""Thin HTTP client that sends Anthropic Messages API requests through the gateway."""

from __future__ import annotations

import os

import httpx


class GatewayClient:
    """Sends requests to the Secure AI Gateway (Layer 1) at /v1/messages.

    Uses Bearer-token auth and raw Messages API JSON — NOT the Anthropic SDK —
    because the gateway *is* the API endpoint.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8080",
        api_key: str | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.environ.get("GATEWAY_API_KEY", "")
        self._client = httpx.Client(timeout=120.0)

    def send_message(
        self,
        system: str,
        user_message: str,
        model: str = "claude-sonnet-4-20250514",
        max_tokens: int = 4096,
    ) -> dict:
        """Send a single user message through the gateway and return the raw response dict."""
        response = self._client.post(
            f"{self.base_url}/v1/messages",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "X-User-ID": "otbi-agent",
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": model,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": user_message}],
            },
        )
        response.raise_for_status()
        return response.json()

    def extract_text(self, response: dict) -> str:
        """Extract concatenated text content from an Anthropic Messages API response."""
        parts: list[str] = []
        for block in response.get("content", []):
            if block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "\n".join(parts)

    def close(self) -> None:
        self._client.close()
