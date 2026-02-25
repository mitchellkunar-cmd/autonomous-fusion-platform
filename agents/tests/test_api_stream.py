"""Tests for the WebSocket streaming endpoint."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from api.jobs import JobStatus, _lock, _store, create_job, update_job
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


class TestWebSocketStream:

    def test_stream_nonexistent_job(self, client: TestClient) -> None:
        with client.websocket_connect("/v1/agents/stream/missing") as ws:
            data = ws.receive_json()
            assert data["type"] == "error"
            assert "not found" in data["data"].lower()

    def test_stream_completed_job(self, client: TestClient) -> None:
        job = create_job(agent_type="fbdi")
        update_job(job.id, progress_message="Step 1")
        update_job(
            job.id,
            status=JobStatus.COMPLETED,
            result={"output": "done"},
            progress_message="Finished",
        )

        with client.websocket_connect(f"/v1/agents/stream/{job.id}") as ws:
            messages = []
            for _ in range(10):  # Collect up to 10 messages
                try:
                    data = ws.receive_json(mode="text")
                    messages.append(data)
                    if data["type"] in ("complete", "error"):
                        break
                except Exception:
                    break

            types = [m["type"] for m in messages]
            assert "progress" in types
            assert "complete" in types

    def test_stream_failed_job(self, client: TestClient) -> None:
        job = create_job(agent_type="setup")
        update_job(
            job.id,
            status=JobStatus.FAILED,
            error="Something went wrong",
        )

        with client.websocket_connect(f"/v1/agents/stream/{job.id}") as ws:
            messages = []
            for _ in range(5):
                try:
                    data = ws.receive_json(mode="text")
                    messages.append(data)
                    if data["type"] in ("complete", "error"):
                        break
                except Exception:
                    break

            error_msgs = [m for m in messages if m["type"] == "error"]
            assert len(error_msgs) >= 1
            assert "Something went wrong" in error_msgs[0]["data"]
