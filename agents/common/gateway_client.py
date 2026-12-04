"""Thin HTTP client that sends Anthropic Messages API requests through the gateway."""

from __future__ import annotations

import os
import time
from typing import Any, Callable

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
        user_id: str = "agent",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.environ.get("GATEWAY_API_KEY", "")
        self._user_id = user_id
        self._client = httpx.Client(timeout=120.0)

    def send_message(
        self,
        system: str,
        user_message: str,
        model: str = "claude-sonnet-4-20250514",
        max_tokens: int = 4096,
        retries: int = 3,
    ) -> dict:
        """Send a single user message through the gateway and return the raw response dict."""
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            response = self._client.post(
                f"{self.base_url}/v1/messages",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "X-User-ID": self._user_id,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": model,
                    "max_tokens": max_tokens,
                    "system": system,
                    "messages": [{"role": "user", "content": user_message}],
                },
            )
            if response.status_code == 529 and attempt < retries:
                wait = 2 ** attempt  # 1s, 2s, 4s
                time.sleep(wait)
                continue
            if response.status_code >= 400:
                last_exc = httpx.HTTPStatusError(
                    f"Gateway returned {response.status_code}: {response.text}",
                    request=response.request,
                    response=response,
                )
                raise last_exc
            return response.json()
        raise last_exc  # type: ignore[misc]

    def extract_text(self, response: dict) -> str:
        """Extract concatenated text content from an Anthropic Messages API response."""
        parts: list[str] = []
        for block in response.get("content", []):
            if block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "\n".join(parts)

    def send_with_tools(
        self,
        system: str,
        user_message: str,
        tools: list[dict],
        tool_handler: Callable[[str, dict], Any],
        model: str = "claude-sonnet-4-20250514",
        max_tokens: int = 4096,
        max_iterations: int = 10,
        on_progress: Callable[[str], None] | None = None,
    ) -> dict:
        """Run a tool-use loop until Claude stops calling tools.

        ``tool_handler`` is called for every ``tool_use`` block Claude emits.
        It receives ``(tool_name, tool_input)`` and must return a JSON-serializable
        result, which is sent back as the corresponding ``tool_result`` block.

        Returns a dict with:
        - ``final_response``: the last Anthropic Messages response (contains the final text)
        - ``messages``: the full message history that was assembled
        - ``tool_calls``: list of ``{name, input, output}`` for each tool invocation
        """
        messages: list[dict] = [{"role": "user", "content": user_message}]
        tool_calls: list[dict] = []

        for iteration in range(max_iterations):
            response = self._post_messages(
                system=system,
                messages=messages,
                model=model,
                max_tokens=max_tokens,
                tools=tools,
            )

            stop_reason = response.get("stop_reason")
            messages.append({"role": "assistant", "content": response.get("content", [])})

            if stop_reason != "tool_use":
                return {
                    "final_response": response,
                    "messages": messages,
                    "tool_calls": tool_calls,
                }

            # Execute every tool_use block in this assistant turn
            tool_results: list[dict] = []
            for block in response.get("content", []):
                if block.get("type") != "tool_use":
                    continue
                tool_name = block.get("name", "")
                tool_input = block.get("input", {}) or {}
                tool_use_id = block.get("id", "")

                if on_progress is not None:
                    on_progress(f"Calling tool: {tool_name}")

                try:
                    output = tool_handler(tool_name, tool_input)
                    is_error = False
                except Exception as exc:
                    output = {"error": str(exc), "type": type(exc).__name__}
                    is_error = True

                tool_calls.append({"name": tool_name, "input": tool_input, "output": output, "is_error": is_error})

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_use_id,
                        "content": _serialize_tool_result(output),
                        "is_error": is_error,
                    }
                )

            messages.append({"role": "user", "content": tool_results})

        # Hit max_iterations without a natural stop — return what we have
        return {
            "final_response": response,
            "messages": messages,
            "tool_calls": tool_calls,
            "max_iterations_reached": True,
        }

    def _post_messages(
        self,
        system: str,
        messages: list[dict],
        model: str,
        max_tokens: int,
        tools: list[dict] | None = None,
    ) -> dict:
        """Low-level POST to /v1/messages with retry on 529."""
        body: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
        }
        if tools:
            body["tools"] = tools

        last_exc: Exception | None = None
        for attempt in range(4):
            response = self._client.post(
                f"{self.base_url}/v1/messages",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "X-User-ID": self._user_id,
                    "anthropic-version": "2023-06-01",
                },
                json=body,
            )
            if response.status_code == 529 and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            if response.status_code >= 400:
                last_exc = httpx.HTTPStatusError(
                    f"Gateway returned {response.status_code}: {response.text}",
                    request=response.request,
                    response=response,
                )
                raise last_exc
            return response.json()
        raise last_exc  # type: ignore[misc]

    def close(self) -> None:
        self._client.close()


def _serialize_tool_result(value: Any) -> str:
    """Anthropic accepts string or list[content_block] for tool_result.content. We always send a string."""
    import json as _json

    if isinstance(value, str):
        return value
    try:
        return _json.dumps(value, default=str)
    except Exception:
        return str(value)
