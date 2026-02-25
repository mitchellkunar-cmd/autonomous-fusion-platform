"""Job status and listing endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from api.auth import require_api_key
from api.jobs import Job, get_job, list_jobs

router = APIRouter(prefix="/v1/agents", tags=["jobs"], dependencies=[Depends(require_api_key)])


@router.get("/status/{job_id}")
async def job_status(job_id: str) -> dict:
    """Return the current status (and result if complete) for a job."""
    job: Job | None = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job.model_dump(mode="json")


@router.get("/jobs")
async def jobs_list(limit: int = 50) -> list[dict]:
    """Return the most recent jobs."""
    return [j.model_dump(mode="json") for j in list_jobs(limit=limit)]
