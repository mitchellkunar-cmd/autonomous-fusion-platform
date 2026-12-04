"""Tests for the Fusion REST API client and per-request factory."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from common.fusion_client import FusionClient, create_fusion_client_from_request
from common.schemas import ConnectionProfile


@pytest.fixture
def profile() -> ConnectionProfile:
    return ConnectionProfile(
        name="test",
        base_url="https://fa-test.oraclecloud.com",
        username="admin",
        password="secret",
    )


@pytest.fixture
def mock_httpx():
    """Patch httpx.Client so no real HTTP calls are made."""
    with patch("common.fusion_client.httpx.Client") as mock_cls:
        mock_client = MagicMock()
        mock_cls.return_value = mock_client
        yield mock_client


class TestFusionClient:

    def test_get_returns_json(self, profile: ConnectionProfile, mock_httpx: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"items": [{"Id": 1}], "count": 1}
        mock_response.raise_for_status.return_value = None
        mock_httpx.get.return_value = mock_response

        client = FusionClient(profile)
        result = client.get("/fscmRestApi/resources/11.13.18.05/inventoryOrganizations")
        assert result["count"] == 1
        assert len(result["items"]) == 1

    def test_get_items(self, profile: ConnectionProfile, mock_httpx: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"items": [{"Id": 1}, {"Id": 2}], "count": 2}
        mock_response.raise_for_status.return_value = None
        mock_httpx.get.return_value = mock_response

        client = FusionClient(profile)
        items = client.get_items("/fscmRestApi/resources/11.13.18.05/inventoryOrganizations")
        assert len(items) == 2

    def test_get_count(self, profile: ConnectionProfile, mock_httpx: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"items": [], "count": 42}
        mock_response.raise_for_status.return_value = None
        mock_httpx.get.return_value = mock_response

        client = FusionClient(profile)
        count = client.get_count("/fscmRestApi/resources/11.13.18.05/inventoryOrganizations")
        assert count == 42

    def test_blocked_methods_raise(self, profile: ConnectionProfile, mock_httpx: MagicMock) -> None:
        client = FusionClient(profile)
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with pytest.raises(ValueError, match="not allowed"):
                client.execute_test("/some/endpoint", method=method)

    def test_get_method_allowed(self, profile: ConnectionProfile, mock_httpx: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"items": []}
        mock_response.raise_for_status.return_value = None
        mock_httpx.get.return_value = mock_response

        client = FusionClient(profile)
        result = client.execute_test("/some/endpoint", method="GET")
        assert "items" in result

    def test_basic_auth_header(self, profile: ConnectionProfile, mock_httpx: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"items": []}
        mock_response.raise_for_status.return_value = None
        mock_httpx.get.return_value = mock_response

        client = FusionClient(profile)
        client.get("/test")

        call_args = mock_httpx.get.call_args
        headers = call_args.kwargs.get("headers", {})
        assert "Authorization" in headers
        assert headers["Authorization"].startswith("Basic ")

    def test_bearer_auth_header(self, mock_httpx: MagicMock) -> None:
        profile = ConnectionProfile(
            name="test",
            base_url="https://fa-test.oraclecloud.com",
            username="",
            auth_token="my-token-123",
        )
        mock_response = MagicMock()
        mock_response.json.return_value = {"items": []}
        mock_response.raise_for_status.return_value = None
        mock_httpx.get.return_value = mock_response

        client = FusionClient(profile)
        client.get("/test")

        call_args = mock_httpx.get.call_args
        headers = call_args.kwargs.get("headers", {})
        assert headers["Authorization"] == "Bearer my-token-123"

    def test_query_params_passed(self, profile: ConnectionProfile, mock_httpx: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.json.return_value = {"items": []}
        mock_response.raise_for_status.return_value = None
        mock_httpx.get.return_value = mock_response

        client = FusionClient(profile)
        client.get("/test", params={"q": "Name='Test'"})

        call_args = mock_httpx.get.call_args
        params = call_args.kwargs.get("params", {})
        assert params["q"] == "Name='Test'"

    def test_close(self, profile: ConnectionProfile, mock_httpx: MagicMock) -> None:
        client = FusionClient(profile)
        client.close()
        mock_httpx.close.assert_called_once()


class TestCreateFusionClientFromRequest:

    def test_returns_client_with_credentials(self, mock_httpx: MagicMock) -> None:
        client = create_fusion_client_from_request(
            fusion_base_url="https://fa-test.oraclecloud.com",
            fusion_username="user",
            fusion_password="pass",
        )
        assert client is not None
        client.close()

    def test_returns_none_without_url(self, mock_httpx: MagicMock) -> None:
        with patch("api.config.settings") as mock_settings:
            mock_settings.fusion_base_url = ""
            result = create_fusion_client_from_request(
                fusion_username="user",
                fusion_password="pass",
            )
            assert result is None

    def test_returns_none_without_credentials(self, mock_httpx: MagicMock) -> None:
        result = create_fusion_client_from_request(
            fusion_base_url="https://fa-test.oraclecloud.com",
        )
        assert result is None

    def test_falls_back_to_env_url(self, mock_httpx: MagicMock) -> None:
        with patch("api.config.settings") as mock_settings:
            mock_settings.fusion_base_url = "https://fa-default.oraclecloud.com"
            client = create_fusion_client_from_request(
                fusion_username="user",
                fusion_password="pass",
            )
            assert client is not None
            client.close()

    def test_auth_token_alternative(self, mock_httpx: MagicMock) -> None:
        client = create_fusion_client_from_request(
            fusion_base_url="https://fa-test.oraclecloud.com",
            fusion_auth_token="my-token",
        )
        assert client is not None
        client.close()
