"""FBDI agent endpoint — generates FBDI file definitions from natural language."""

from __future__ import annotations

import threading
import traceback
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, update_job

router = APIRouter(prefix="/v1/agents", tags=["fbdi"], dependencies=[Depends(require_api_key)])


class FbdiRequest(BaseModel):
    instruction: str
    output_format: Literal["json", "csv"] = "json"
    gateway_url: str | None = Field(default=None, description="Override the default gateway URL")


def _run_fbdi_pipeline(job_id: str, request: FbdiRequest) -> None:
    """Execute the FBDI agent pipeline in a background thread."""
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Initialising gateway client")

        from otbi_agent.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        client = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key)

        try:
            update_job(job_id, progress_message="Resolving FBDI template")

            # Import the FBDI pipeline components.
            # These are expected to exist in fbdi_agent/ once the agent is implemented.
            from fbdi_agent.template_resolver import TemplateResolver
            from fbdi_agent.file_generator import FileGenerator
            from fbdi_agent.validator import FbdiValidator

            resolver = TemplateResolver(client)
            template = resolver.resolve(request.instruction)
            update_job(job_id, progress_message="Generating file definition")

            generator = FileGenerator(client)
            file_def = generator.generate(template, output_format=request.output_format)
            update_job(job_id, progress_message="Validating FBDI output")

            validator = FbdiValidator()
            validation = validator.validate(file_def)

            result = {
                "file_definition": file_def if isinstance(file_def, dict) else file_def.model_dump(),
                "validation": validation if isinstance(validation, dict) else validation.model_dump(),
                "output_format": request.output_format,
            }
            update_job(job_id, status=JobStatus.COMPLETED, result=result, progress_message="Done")
        finally:
            client.close()

    except ImportError as exc:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=f"FBDI agent modules not yet available: {exc}",
            progress_message="Pipeline failed — missing agent module",
        )
    except Exception:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=traceback.format_exc(),
            progress_message="Pipeline failed",
        )


@router.post("/fbdi")
async def run_fbdi(request: FbdiRequest) -> dict:
    """Create and start an FBDI agent job."""
    job = create_job(agent_type="fbdi")
    thread = threading.Thread(target=_run_fbdi_pipeline, args=(job.id, request), daemon=True)
    thread.start()
    return {"job_id": job.id, "status": job.status.value}
