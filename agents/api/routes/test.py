"""Test agent endpoint — runs test plans and regression suites."""

from __future__ import annotations

import json
import logging
import threading
import traceback
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, update_job
from common.schemas import FusionCredentialsMixin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/agents", tags=["test"], dependencies=[Depends(require_api_key)])


class TestRequest(FusionCredentialsMixin):
    plan_json: dict[str, Any] | None = Field(default=None, description="A setup plan to test")
    fbdi_file: dict[str, Any] | None = Field(default=None, description="An FBDI file definition to test")
    connection: dict[str, Any] | None = Field(default=None, description="Legacy: Fusion connection dict")
    suite_id: str | None = Field(default=None, description="Regression suite id to load and replay")
    gateway_url: str | None = Field(default=None, description="Override the default gateway URL")


def _run_test_pipeline(job_id: str, request: TestRequest) -> None:
    """Execute the test agent pipeline in a background thread."""
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Initialising gateway client")

        from otbi_agent.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        client = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key, user_id="test-agent")

        # Create Fusion client for test validation — read-only
        # Priority: per-request credential fields → legacy connection dict → no Fusion
        from common.fusion_client import FusionClient, create_fusion_client_from_request
        from common.schemas import ConnectionProfile

        fusion = None
        if request.fusion_username or request.fusion_auth_token:
            fusion = create_fusion_client_from_request(
                fusion_base_url=request.fusion_base_url,
                fusion_username=request.fusion_username or "",
                fusion_password=request.fusion_password or "",
                fusion_auth_token=request.fusion_auth_token or "",
                read_only=True,
            )
        elif request.connection:
            profile = ConnectionProfile(**request.connection)
            fusion = FusionClient(profile=profile, read_only=True)

        try:
            from test_agent.test_plan_generator import TestPlanGenerator
            from test_agent.test_executor import TestExecutor
            from test_agent.regression_builder import RegressionBuilder
            from test_agent.schemas import TestPlan

            # Resolve input into a TestPlan
            if request.suite_id:
                update_job(job_id, progress_message=f"Loading regression suite {request.suite_id}")
                builder = RegressionBuilder()
                suite_data = builder.load_suite(request.suite_id)
                test_plan = builder.suite_to_plan(request.suite_id)
            elif request.plan_json:
                update_job(job_id, progress_message="Generating test plan from setup plan")
                plan_gen = TestPlanGenerator(client)
                test_plan = plan_gen.generate_simple(request.plan_json)
            elif request.fbdi_file:
                update_job(job_id, progress_message="Generating FBDI validation tests")
                plan_gen = TestPlanGenerator(client)
                test_plan = plan_gen.generate_simple({
                    "plan_name": "FBDI Validation",
                    "description": "Validate FBDI file import",
                    "steps": [],
                })
            else:
                update_job(
                    job_id,
                    status=JobStatus.FAILED,
                    error="Provide at least one of: plan_json, fbdi_file, or suite_id",
                    progress_message="Validation error",
                )
                return

            # Execute tests if Fusion is available
            if fusion is not None:
                update_job(job_id, progress_message="Running tests against Fusion")
                executor = TestExecutor(fusion)
                report = executor.execute_plan(test_plan)
                results = report.model_dump()
            else:
                update_job(job_id, progress_message="No Fusion connection — returning test plan only")
                results = test_plan.model_dump()

            result = {
                "test_results": results,
                "fusion_connected": fusion is not None,
            }

            # Summarize test results via Claude
            update_job(job_id, progress_message="Summarizing test results")
            test_data = result["test_results"]
            summary_prompt = (
                f"Here are the test execution results:\n\n"
                f"{json.dumps(test_data, indent=2, default=str)}\n\n"
                "Summarize the test results clearly: how many passed, how many failed, "
                "key findings, and any issues that need attention."
            )
            summary_response = client.send_message(
                system="You are a helpful Oracle Fusion test results analyst. Summarize test results clearly.",
                user_message=summary_prompt,
            )
            result["summary"] = client.extract_text(summary_response)

            update_job(job_id, status=JobStatus.COMPLETED, result=result, progress_message="Done")
        finally:
            client.close()
            if fusion is not None:
                fusion.close()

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
