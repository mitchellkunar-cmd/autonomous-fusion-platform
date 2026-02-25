"""Setup agent endpoint — generates Fusion setup plans from instructions."""

from __future__ import annotations

import threading
import traceback

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, update_job

router = APIRouter(prefix="/v1/agents", tags=["setup"], dependencies=[Depends(require_api_key)])


class SetupRequest(BaseModel):
    instruction: str
    simple: bool = False
    gateway_url: str | None = Field(default=None, description="Override the default gateway URL")


def _run_setup_pipeline(job_id: str, request: SetupRequest) -> None:
    """Execute the setup agent pipeline in a background thread."""
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Initialising gateway client")

        from otbi_agent.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        client = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key)

        try:
            update_job(job_id, progress_message="Resolving tasks")

            from setup_agent.task_resolver import TaskResolver
            from setup_agent.dependency_engine import DependencyEngine
            from setup_agent.plan_generator import PlanGenerator
            from setup_agent.validator import SetupValidator

            resolver = TaskResolver(client)
            tasks = resolver.resolve(request.instruction, simple=request.simple)
            update_job(job_id, progress_message="Building dependency graph")

            engine = DependencyEngine()
            graph = engine.build(tasks)
            update_job(job_id, progress_message="Generating setup plan")

            generator = PlanGenerator(client)
            plan = generator.generate(graph)
            update_job(job_id, progress_message="Validating plan")

            validator = SetupValidator()
            validation = validator.validate(plan)

            result = {
                "plan": plan if isinstance(plan, dict) else plan.model_dump(),
                "validation": validation if isinstance(validation, dict) else validation.model_dump(),
            }
            update_job(job_id, status=JobStatus.COMPLETED, result=result, progress_message="Done")
        finally:
            client.close()

    except ImportError as exc:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=f"Setup agent modules not yet available: {exc}",
            progress_message="Pipeline failed — missing agent module",
        )
    except Exception:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=traceback.format_exc(),
            progress_message="Pipeline failed",
        )


@router.post("/setup")
async def run_setup(request: SetupRequest) -> dict:
    """Create and start a setup agent job."""
    job = create_job(agent_type="setup")
    thread = threading.Thread(target=_run_setup_pipeline, args=(job.id, request), daemon=True)
    thread.start()
    return {"job_id": job.id, "status": job.status.value}
