"""General-purpose chat endpoint — answers questions via the gateway without task-specific pipelines."""

from __future__ import annotations

import threading
import traceback

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, update_job

router = APIRouter(prefix="/v1/agents", tags=["chat"], dependencies=[Depends(require_api_key)])

_SYSTEM_PROMPT = """\
You are a helpful assistant for the Autonomous Fusion Platform — an enterprise AI platform \
for Oracle Fusion Cloud development, testing, and operations.

The platform has these components:

1. **Secure AI Gateway** — A reverse proxy that sits between users/agents and the Anthropic \
Claude API. It sanitizes sensitive data (PII, Oracle object IDs, credentials), enforces \
policies, and logs every interaction for audit.

2. **Setup Planner Agent** — Takes natural language instructions and generates Oracle Fusion \
Cloud setup plans. It resolves which setup tasks are needed (e.g., create inventory \
organization, configure chart of accounts), builds a dependency graph, and produces an \
ordered execution plan. Covers SCM (Inventory, Order Management, Purchasing, Manufacturing, \
Costing, Planning) and ERP Financials modules.

3. **FBDI Agent** — Generates File-Based Data Import templates and file definitions from \
natural language. Helps users create properly formatted CSV/JSON import files for Oracle \
Fusion bulk data loading.

4. **Test Agent** — Validates configurations, runs regression tests, and certifies builds \
against Oracle Fusion environments.

Answer questions clearly and concisely. If the user's question is about Oracle Fusion Cloud \
concepts, setup tasks, or how this platform works, provide helpful explanations. If they \
seem to want to execute an action (create something, generate a template, run tests), \
suggest they use the appropriate agent from the workspace dropdown.
"""


class ChatRequest(BaseModel):
    instruction: str
    gateway_url: str | None = Field(default=None, description="Override the default gateway URL")


def _run_chat_pipeline(job_id: str, request: ChatRequest) -> None:
    """Send the user's message to Claude via the gateway and return the response."""
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Connecting to gateway")

        from otbi_agent.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        client = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key, user_id="chat-agent")

        try:
            update_job(job_id, progress_message="Thinking...")
            response = client.send_message(system=_SYSTEM_PROMPT, user_message=request.instruction)
            answer = client.extract_text(response)
            update_job(job_id, status=JobStatus.COMPLETED, result={"answer": answer}, progress_message="Done")
        finally:
            client.close()

    except Exception:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=traceback.format_exc(),
            progress_message="Chat failed",
        )


@router.post("/chat")
async def run_chat(request: ChatRequest) -> dict:
    """Create and start a general-purpose chat job."""
    job = create_job(agent_type="chat")
    thread = threading.Thread(target=_run_chat_pipeline, args=(job.id, request), daemon=True)
    thread.start()
    return {"job_id": job.id, "status": job.status.value}
