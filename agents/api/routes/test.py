"""Test agent endpoint — runs test plans and regression suites."""

from __future__ import annotations

import threading
import traceback
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, update_job

router = APIRouter(prefix="/v1/agents", tags=["test"], dependencies=[Depends(require_api_key)])


class TestRequest(BaseModel):
    plan_json: dict[str, Any] | None = Field(default=None, description="A setup plan to test")
    fbdi_file: dict[str, Any] | None = Field(default=None, description="An FBDI file definition to test")
    connection: dict[str, Any] | None = Field(default=None, description="Fusion connection details")
    suite_id: str | None = Field(default=None, description="Regression suite id to load and replay")
    gateway_url: str | None = Field(default=None, description="Override the default gateway URL")


def _run_test_pipeline(job_id: str, request: TestRequest) -> None:
    """Execute the test agent pipeline in a background thread."""
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Initialising gateway client")

        from otbi_agent.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        client = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key)

        try:
            from test_agent.runner import TestRunner

            runner = TestRunner(client)

            # If a regression suite id is provided, load it first.
            if request.suite_id:
                update_job(job_id, progress_message=f"Loading regression suite {request.suite_id}")
                from test_agent.regression import RegressionBuilder

                builder = RegressionBuilder()
                plan = builder.load_suite(request.suite_id)
            elif request.plan_json:
                plan = request.plan_json
            elif request.fbdi_file:
                plan = {"type": "fbdi_validation", "fbdi_file": request.fbdi_file}
            else:
                update_job(
                    job_id,
                    status=JobStatus.FAILED,
                    error="Provide at least one of: plan_json, fbdi_file, or suite_id",
                    progress_message="Validation error",
                )
                return

            update_job(job_id, progress_message="Running tests")
            results = runner.run(plan, connection=request.connection)

            result = {
                "test_results": results if isinstance(results, dict) else results.model_dump(),
            }
            update_job(job_id, status=JobStatus.COMPLETED, result=result, progress_message="Done")
        finally:
            client.close()

    except ImportError as exc:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=f"Test agent modules not yet available: {exc}",
            progress_message="Pipeline failed — missing agent module",
        )
    except Exception:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=traceback.format_exc(),
            progress_message="Pipeline failed",
        )


@router.post("/test")
async def run_test(request: TestRequest) -> dict:
    """Create and start a test agent job."""
    job = create_job(agent_type="test")
    thread = threading.Thread(target=_run_test_pipeline, args=(job.id, request), daemon=True)
    thread.start()
    return {"job_id": job.id, "status": job.status.value}
