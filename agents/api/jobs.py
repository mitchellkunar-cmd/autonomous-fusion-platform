"""In-memory job store for tracking background agent runs.

A simple dict-based store that can be swapped for Redis later by
replacing the module-level functions with Redis-backed equivalents.
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Job(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    status: JobStatus = JobStatus.PENDING
    agent_type: str = ""
    result: dict[str, Any] | None = None
    error: str | None = None
    progress: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


_store: dict[str, Job] = {}
_lock = threading.Lock()

# Maximum number of jobs retained in memory.
_MAX_JOBS = 1000


def create_job(agent_type: str) -> Job:
    """Create a new pending job and add it to the store."""
    job = Job(agent_type=agent_type)
    with _lock:
        # Evict oldest jobs when the store is full.
        if len(_store) >= _MAX_JOBS:
            oldest_key = next(iter(_store))
            del _store[oldest_key]
        _store[job.id] = job
    return job


def get_job(job_id: str) -> Job | None:
    """Return a job by id, or ``None`` if not found."""
    with _lock:
        return _store.get(job_id)


def update_job(
    job_id: str,
    *,
    status: JobStatus | None = None,
    result: dict[str, Any] | None = None,
    error: str | None = None,
    progress_message: str | None = None,
) -> Job | None:
    """Update fields on an existing job. Returns the updated job or ``None``."""
    with _lock:
        job = _store.get(job_id)
        if job is None:
            return None
        if status is not None:
            job.status = status
        if result is not None:
            job.result = result
        if error is not None:
            job.error = error
        if progress_message is not None:
            job.progress.append(progress_message)
        job.updated_at = datetime.now(timezone.utc)
        return job


def list_jobs(limit: int = 50) -> list[Job]:
    """Return the most recent *limit* jobs, newest first."""
    with _lock:
        jobs = list(_store.values())
    jobs.sort(key=lambda j: j.created_at, reverse=True)
    return jobs[:limit]
