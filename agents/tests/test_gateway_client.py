"""Tests for the gateway HTTP client."""

from __future__ import annotations

import httpx
import pytest
import respx

from common.gateway_client import GatewayClient


@pytest.fixture
def client() -> GatewayClient:
    return GatewayClient(base_url="http://test-gateway:8080", api_key="test-key-123")


class TestGatewayClient:

    @respx.mock
    def test_send_message_success(self, client: GatewayClient) -> None:
        route = respx.post("http://test-gateway:8080/v1/messages").respond(
            json={
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "content": [{"type": "text", "text": "Hello from Claude"}],
                "usage": {"input_tokens": 10, "output_tokens": 5},
            }
        )

        resp = client.send_message(system="You are helpful", user_message="Hi")
        assert route.called
        assert resp["content"][0]["text"] == "Hello from Claude"

    @respx.mock
    def test_auth_header_sent(self, client: GatewayClient) -> None:
        route = respx.post("http://test-gateway:8080/v1/messages").respond(
            json={"content": [{"type": "text", "text": "ok"}]}
        )

        client.send_message(system="test", user_message="test")
        request = route.calls[0].request
        assert request.headers["authorization"] == "Bearer test-key-123"
        assert request.headers["x-user-id"] == "agent"
        assert request.headers["anthropic-version"] == "2023-06-01"

    @respx.mock
    def test_custom_user_id(self) -> None:
        route = respx.post("http://test-gateway:8080/v1/messages").respond(
            json={"content": [{"type": "text", "text": "ok"}]}
        )

        custom_client = GatewayClient(
            base_url="http://test-gateway:8080", api_key="key", user_id="fbdi-agent"
        )
        custom_client.send_message(system="test", user_message="test")
        request = route.calls[0].request
        assert request.headers["x-user-id"] == "fbdi-agent"
        custom_client.close()

    @respx.mock
    def test_request_body_shape(self, client: GatewayClient) -> None:
        route = respx.post("http://test-gateway:8080/v1/messages").respond(
            json={"content": [{"type": "text", "text": "ok"}]}
        )

        client.send_message(system="sys prompt", user_message="user msg")
        import json
        body = json.loads(route.calls[0].request.content)
        assert body["system"] == "sys prompt"
        assert body["messages"] == [{"role": "user", "content": "user msg"}]
        assert body["model"] == "claude-sonnet-4-20250514"
        assert body["max_tokens"] == 4096

    @respx.mock
    def test_http_error_raises(self, client: GatewayClient) -> None:
        respx.post("http://test-gateway:8080/v1/messages").respond(status_code=401)
        with pytest.raises(httpx.HTTPStatusError):
            client.send_message(system="test", user_message="test")

    @respx.mock
    def test_server_error_raises(self, client: GatewayClient) -> None:
        respx.post("http://test-gateway:8080/v1/messages").respond(status_code=502)
        with pytest.raises(httpx.HTTPStatusError):
            client.send_message(system="test", user_message="test")

    def test_extract_text_single_block(self, client: GatewayClient) -> None:
        resp = {
            "content": [{"type": "text", "text": "Hello world"}]
        }
        assert client.extract_text(resp) == "Hello world"

    def test_extract_text_multiple_blocks(self, client: GatewayClient) -> None:
        resp = {
            "content": [
                {"type": "text", "text": "Part 1"},
                {"type": "text", "text": "Part 2"},
            ]
        }
        assert client.extract_text(resp) == "Part 1\nPart 2"

    def test_extract_text_empty(self, client: GatewayClient) -> None:
        assert client.extract_text({"content": []}) == ""
        assert client.extract_text({}) == ""

    def test_backward_compat_import(self) -> None:
        """Verify the re-export shim at otbi_agent.gateway_client still works."""
        from otbi_agent.gateway_client import GatewayClient as OldImport
        assert OldImport is GatewayClient
