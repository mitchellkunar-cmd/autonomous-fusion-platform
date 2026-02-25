"""WebSocket endpoint for streaming job progress in real time."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api.jobs import JobStatus, get_job

router = APIRouter(tags=["stream"])

# Polling interval (seconds) — how often we check for new progress messages.
_POLL_INTERVAL = 0.3


@router.websocket("/v1/agents/stream/{job_id}")
async def stream_job(websocket: WebSocket, job_id: str) -> None:
    """Stream progress messages for *job_id* over a WebSocket.

    The client connects after the ``POST`` that creates the job.  Messages
    are JSON objects with the shape::

        {"type": "progress" | "complete" | "error", "data": ...}

    The connection is closed by the server once the job reaches a terminal
    state (completed or failed).
    """
    await websocket.accept()

    job = get_job(job_id)
    if job is None:
        await websocket.send_json({"type": "error", "data": "Job not found"})
        await websocket.close(code=4004)
        return

    # Track how many progress messages we've already sent.
    sent_index = 0

    try:
        while True:
            job = get_job(job_id)
            if job is None:
                await websocket.send_json({"type": "error", "data": "Job disappeared"})
                break

            # Send any new progress messages.
            new_messages = job.progress[sent_index:]
            for msg in new_messages:
                await websocket.send_json({"type": "progress", "data": msg})
                sent_index += 1

            # Check terminal states.
            if job.status == JobStatus.COMPLETED:
                await websocket.send_json({
                    "type": "complete",
                    "data": job.result,
                })
                break

            if job.status == JobStatus.FAILED:
                await websocket.send_json({
                    "type": "error",
                    "data": job.error or "Unknown error",
                })
                break

            await asyncio.sleep(_POLL_INTERVAL)

    except WebSocketDisconnect:
        pass  # Client disconnected — nothing to clean up.
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
