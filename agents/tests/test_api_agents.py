"""Tests for the FBDI, Setup, and Test agent API endpoints."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from api.jobs import _store, _lock, get_job, JobStatus
from api.main import app


@pytest.fixture(autouse=True)
def _clear_job_store():
    with _lock:
        _store.clear()
    yield
    with _lock:
        _store.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class TestFbdiEndpoint:

    def test_fbdi_creates_job(self, client: TestClient) -> None:
        resp = client.post(
            "/v1/agents/fbdi",
            json={"instruction": "Generate AP invoice FBDI template"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "job_id" in data
        assert data["status"] in ("pending", "running")

    def test_fbdi_job_tracked(self, client: TestClient) -> None:
        resp = client.post(
            "/v1/agents/fbdi",
            json={"instruction": "test", "output_format": "csv"},
        )
        job_id = resp.json()["job_id"]
        # Give the background thread a moment to start
        time.sleep(0.1)
        job = get_job(job_id)
        assert job is not None
        assert job.agent_type == "fbdi"

    def test_fbdi_missing_instruction(self, client: TestClient) -> None:
        resp = client.post("/v1/agents/fbdi", json={})
        # Pydantic validation error
        assert resp.status_code == 422


class TestSetupEndpoint:

    def test_setup_creates_job(self, client: TestClient) -> None:
        resp = client.post(
            "/v1/agents/setup",
            json={"instruction": "Set up Dallas inventory org"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "job_id" in data

    def test_setup_simple_mode(self, client: TestClient) -> None:
        resp = client.post(
            "/v1/agents/setup",
            json={"instruction": "Create org", "simple": True},
        )
        assert resp.status_code == 200

    def test_setup_missing_instruction(self, client: TestClient) -> None:
        resp = client.post("/v1/agents/setup", json={})
        assert resp.status_code == 422


class TestTestEndpoint:

    def test_test_creates_job(self, client: TestClient) -> None:
        resp = client.post(
            "/v1/agents/test",
            json={"suite_id": "scm-inventory-baseline"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "job_id" in data

    def test_test_with_plan_json(self, client: TestClient) -> None:
        resp = client.post(
            "/v1/agents/test",
            json={"plan_json": {"steps": []}},
        )
        assert resp.status_code == 200

    def test_test_empty_request(self, client: TestClient) -> None:
        """Empty body is valid (all fields optional), job will fail at runtime."""
        resp = client.post("/v1/agents/test", json={})
        assert resp.status_code == 200


class TestAuth:

    def test_endpoints_accessible_without_key_in_dev(self, client: TestClient) -> None:
        """When AGENT_API_KEYS is empty (default), auth is disabled."""
        resp = client.get("/v1/agents/jobs")
        assert resp.status_code == 200

    def test_health_accessible_without_auth(self, client: TestClient) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
