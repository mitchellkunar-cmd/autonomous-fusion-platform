"""Tests for the job store and job status endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.jobs import JobStatus, create_job, get_job, list_jobs, update_job, _store, _lock
from api.main import app


@pytest.fixture(autouse=True)
def _clear_job_store():
    """Clear the in-memory job store before each test."""
    with _lock:
        _store.clear()
    yield
    with _lock:
        _store.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


class TestJobStore:

    def test_create_job(self) -> None:
        job = create_job(agent_type="fbdi")
        assert job.status == JobStatus.PENDING
        assert job.agent_type == "fbdi"
        assert job.id

    def test_get_job(self) -> None:
        job = create_job(agent_type="setup")
        fetched = get_job(job.id)
        assert fetched is not None
        assert fetched.id == job.id

    def test_get_missing_job(self) -> None:
        assert get_job("nonexistent") is None

    def test_update_job_status(self) -> None:
        job = create_job(agent_type="test")
        updated = update_job(job.id, status=JobStatus.RUNNING)
        assert updated is not None
        assert updated.status == JobStatus.RUNNING

    def test_update_job_progress(self) -> None:
        job = create_job(agent_type="fbdi")
        update_job(job.id, progress_message="Step 1")
        update_job(job.id, progress_message="Step 2")
        fetched = get_job(job.id)
        assert fetched is not None
        assert fetched.progress == ["Step 1", "Step 2"]

    def test_update_job_result(self) -> None:
        job = create_job(agent_type="setup")
        update_job(job.id, status=JobStatus.COMPLETED, result={"plan": "done"})
        fetched = get_job(job.id)
        assert fetched is not None
        assert fetched.result == {"plan": "done"}

    def test_update_job_error(self) -> None:
        job = create_job(agent_type="test")
        update_job(job.id, status=JobStatus.FAILED, error="Something broke")
        fetched = get_job(job.id)
        assert fetched is not None
        assert fetched.error == "Something broke"

    def test_list_jobs_ordering(self) -> None:
        create_job(agent_type="fbdi")
        create_job(agent_type="setup")
        create_job(agent_type="test")
        jobs = list_jobs(limit=10)
        assert len(jobs) == 3
        # All three agents present
        types = {j.agent_type for j in jobs}
        assert types == {"fbdi", "setup", "test"}

    def test_list_jobs_limit(self) -> None:
        for _ in range(5):
            create_job(agent_type="fbdi")
        jobs = list_jobs(limit=2)
        assert len(jobs) == 2

    def test_update_nonexistent_job(self) -> None:
        result = update_job("missing", status=JobStatus.RUNNING)
        assert result is None


class TestJobEndpoints:

    def test_job_status_not_found(self, client: TestClient) -> None:
        resp = client.get("/v1/agents/status/nonexistent")
        assert resp.status_code == 404

    def test_job_status_found(self, client: TestClient) -> None:
        job = create_job(agent_type="fbdi")
        resp = client.get(f"/v1/agents/status/{job.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == job.id
        assert data["status"] == "pending"
        assert data["agent_type"] == "fbdi"

    def test_jobs_list_empty(self, client: TestClient) -> None:
        resp = client.get("/v1/agents/jobs")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_jobs_list_with_data(self, client: TestClient) -> None:
        create_job(agent_type="fbdi")
        create_job(agent_type="setup")
        resp = client.get("/v1/agents/jobs?limit=10")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
