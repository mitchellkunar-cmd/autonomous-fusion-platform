"""Tests for the FastAPI agent service health and job endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class TestHealthEndpoint:

    def test_health_returns_ok(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "agents" in data
        assert "fbdi" in data["agents"]
        assert "setup" in data["agents"]
        assert "test" in data["agents"]

    def test_health_includes_gateway_url(self, client: TestClient) -> None:
        resp = client.get("/health")
        data = resp.json()
        assert "gateway_url" in data
