"""FBDI agent endpoint — generates FBDI file definitions from natural language."""

from __future__ import annotations

import json
import logging
import threading
import traceback
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, update_job
from common.schemas import FusionCredentialsMixin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/agents", tags=["fbdi"], dependencies=[Depends(require_api_key)])


class FbdiRequest(FusionCredentialsMixin):
    instruction: str
    output_format: Literal["json", "csv"] = "json"
    gateway_url: str | None = Field(default=None, description="Override the default gateway URL")


def _run_fbdi_pipeline(job_id: str, request: FbdiRequest) -> None:
    """Execute the FBDI agent pipeline in a background thread."""
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Initialising gateway client")

        from otbi_agent.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        client = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key, user_id="fbdi-agent")

        # Create Fusion client from per-request credentials (optional)
        from common.fusion_client import create_fusion_client_from_request

        fusion = create_fusion_client_from_request(
            fusion_base_url=request.fusion_base_url,
            fusion_username=request.fusion_username or "",
            fusion_password=request.fusion_password or "",
            fusion_auth_token=request.fusion_auth_token or "",
            read_only=False,
        )

        try:
            update_job(job_id, progress_message="Resolving FBDI template")

            from fbdi_agent.template_resolver import TemplateResolver
            from fbdi_agent.file_generator import FileGenerator
            from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
            from fbdi_agent.validator import FbdiValidator

            kb = FbdiKnowledgeBase()
            resolver = TemplateResolver(client, kb)
            template = resolver.resolve(request.instruction)
            update_job(job_id, progress_message="Generating file definition")

            generator = FileGenerator(client, kb)
            file_def = generator.generate(request.instruction, template)
            update_job(job_id, progress_message="Validating FBDI output")

            validator = FbdiValidator(kb)
            validation = validator.validate(file_def)

            result = {
                "file_definition": file_def if isinstance(file_def, dict) else file_def.model_dump(),
                "validation": validation if isinstance(validation, dict) else validation.model_dump(),
                "output_format": request.output_format,
            }

            # Upload to Fusion UCM if a Fusion connection is available
            if fusion is not None:
                update_job(job_id, progress_message="Uploading to Fusion UCM")
                try:
                    ucm_response = fusion.post(
                        "/fscmRestApi/resources/11.13.18.05/erpintegrations",
                        json_body=result["file_definition"],
                    )
                    result["ucm_upload"] = ucm_response
                    logger.info("FBDI file uploaded to Fusion UCM")
                except Exception as exc:
                    logger.warning("Fusion UCM upload failed (non-fatal): %s", exc)
                    result["ucm_upload_error"] = str(exc)

            # Summarize results via Claude
            update_job(job_id, progress_message="Summarizing results")
            summary_prompt = (
                f"The user asked: {request.instruction}\n\n"
                f"FBDI file definition generated:\n{json.dumps(result['file_definition'], indent=2, default=str)}\n\n"
            )
            if "ucm_upload" in result:
                summary_prompt += f"UCM upload result:\n{json.dumps(result['ucm_upload'], indent=2, default=str)}\n\n"
            if "ucm_upload_error" in result:
                summary_prompt += f"UCM upload error: {result['ucm_upload_error']}\n\n"
            summary_prompt += "Summarize what was generated/uploaded in a clear, readable format."

            summary_response = client.send_message(
                system="You are a helpful Oracle Fusion FBDI assistant. Summarize file generation and upload results clearly.",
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
