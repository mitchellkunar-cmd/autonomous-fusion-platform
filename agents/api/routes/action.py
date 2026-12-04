"""Action agent — proposes and executes mutating REST calls against Oracle Fusion.

Two endpoints, deliberately separated for safety:

- POST /v1/agents/action/propose
  NL prompt → Claude builds a tool-use proposal (method, path, body, summary) but
  the underlying ``fusion_action`` tool is *not* wired to a real client. The tool
  call output is captured and returned to the dashboard for user review.

- POST /v1/agents/action/execute
  Caller posts the previously-proposed plan back along with Fusion credentials.
  Only here does the call actually fly against Fusion (with a write-enabled
  FusionClient).
"""

from __future__ import annotations

import logging
import re
import threading
import traceback
from typing import Any, Literal

_FUSION_PATH_RE = re.compile(
    r"^/(?:fscm|hcm|crm|salesApi)RestApi/resources/\d{2}\.\d{2}\.\d{2}\.\d{2}/[A-Za-z][A-Za-z0-9_]*(?:/.*)?$"
)
# A path that targets a SPECIFIC RECORD ends with /<id> where id contains digits
_RECORD_PATH_RE = re.compile(
    r"^/(?:fscm|hcm|crm|salesApi)RestApi/resources/\d{2}\.\d{2}\.\d{2}\.\d{2}/[A-Za-z][A-Za-z0-9_]*/[^/]+$"
)

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, update_job
from common.fusion_catalog import catalog_summary_for_prompt
from common.schemas import FusionCredentialsMixin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/agents/action", tags=["action"], dependencies=[Depends(require_api_key)])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ProposeRequest(FusionCredentialsMixin):
    instruction: str
    gateway_url: str | None = Field(default=None)


class ActionPlan(BaseModel):
    method: Literal["POST", "PUT", "PATCH", "DELETE"]
    resource_path: str
    payload: dict | None = None
    query_params: dict[str, str] | None = None
    summary: str = ""
    risk: Literal["low", "medium", "high"] = "medium"


class ExecuteRequest(FusionCredentialsMixin):
    plan: ActionPlan


# ---------------------------------------------------------------------------
# Tool definition (used only in propose mode)
# ---------------------------------------------------------------------------

FUSION_ACTION_TOOL = {
    "name": "propose_fusion_action",
    "description": (
        "Propose a single mutating REST call against Oracle Fusion. "
        "This DOES NOT execute the call — it merely records the proposal for human review. "
        "Pick the appropriate HTTP method, resource path, and payload based on the user's instruction."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "method": {
                "type": "string",
                "enum": ["POST", "PUT", "PATCH", "DELETE"],
                "description": "HTTP method. POST creates, PATCH/PUT updates, DELETE removes.",
            },
            "resource_path": {
                "type": "string",
                "description": "Fusion REST resource path, e.g. '/fscmRestApi/resources/11.13.18.05/suppliers'. For PATCH/PUT/DELETE on a specific record, include the record key, e.g. '/.../suppliers/123456'.",
            },
            "payload": {
                "type": "object",
                "description": "JSON body to send with POST/PUT/PATCH. Use Fusion field names exactly (e.g. 'Supplier', 'Status', 'BusinessRelationship').",
            },
            "query_params": {
                "type": "object",
                "description": "Optional query params (rare for mutations).",
                "additionalProperties": {"type": "string"},
            },
            "summary": {
                "type": "string",
                "description": "One sentence explaining what this call will do in plain English. Shown to the user before they confirm.",
            },
            "risk": {
                "type": "string",
                "enum": ["low", "medium", "high"],
                "description": "Estimated blast radius. high = delete, mass update, or sensitive entity (suppliers, users, ledgers). medium = update single record. low = create draft / non-critical entity.",
            },
        },
        "required": ["method", "resource_path", "summary", "risk"],
    },
}


SYSTEM_PROMPT_TEMPLATE = """\
You are an action-planning agent for Oracle Fusion Cloud. Your job is to take the user's \
plain-English request to MODIFY Fusion and translate it into a single ``propose_fusion_action`` \
tool call. You DO NOT execute anything — a human will review and confirm before any call is made.

RULES:
1. Call ``propose_fusion_action`` exactly once with the best-fit method, path, and payload.
2. Use known-good paths from the catalog below.
3. For updates (PATCH/PUT) and deletes, include the record key in the path \
   (e.g. ``/suppliers/123456``). If the user did not give you a key, ask them in plain text \
   instead of guessing — do not call the tool.
4. Set ``risk`` honestly: DELETE = high; updates to suppliers/customers/users/ledgers = high; \
   single-record updates to ordinary entities = medium; creating a draft = low.
5. After the tool call, write one sentence confirming what the user should review.

FUSION REST CATALOG (writable resources marked W):

{catalog}

Remember: you propose, the human disposes. Never claim an action was completed.
"""


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def _run_propose_pipeline(job_id: str, request: ProposeRequest) -> None:
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Asking Claude to plan the action")

        from common.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        gw = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key, user_id="action-agent")

        proposal_holder: dict[str, Any] = {}

        def handle_tool(tool_name: str, tool_input: dict) -> dict:
            if tool_name != "propose_fusion_action":
                return {"error": f"unknown tool: {tool_name}"}
            # Just capture the proposal — DO NOT execute anything
            proposal_holder.update(tool_input)
            return {"accepted": True, "message": "Proposal recorded for human review."}

        system_prompt = SYSTEM_PROMPT_TEMPLATE.format(catalog=catalog_summary_for_prompt())

        try:
            result = gw.send_with_tools(
                system=system_prompt,
                user_message=request.instruction,
                tools=[FUSION_ACTION_TOOL],
                tool_handler=handle_tool,
                max_iterations=3,
            )
        finally:
            gw.close()

        commentary = gw.extract_text(result["final_response"]) if result.get("final_response") else ""

        if not proposal_holder:
            update_job(
                job_id,
                status=JobStatus.COMPLETED,
                progress_message="Done (no actionable proposal)",
                result={
                    "proposal": None,
                    "commentary": commentary or "I couldn't translate that into a Fusion action. Please rephrase or supply a record key.",
                },
            )
            return

        method = proposal_holder.get("method", "POST")
        path = (proposal_holder.get("resource_path") or "").strip()

        # Validate path shape — refuse hallucinated paths early
        if not _FUSION_PATH_RE.match(path):
            update_job(
                job_id,
                status=JobStatus.COMPLETED,
                progress_message="Proposal rejected (bad path)",
                result={
                    "proposal": None,
                    "commentary": (
                        f"The model proposed a resource path that doesn't look like a real Fusion REST endpoint: {path!r}. "
                        "Try rephrasing with the entity you want to act on."
                    ),
                },
            )
            return

        # Precheck: for PATCH/PUT/DELETE on a specific record, verify it exists
        precheck_note: str | None = None
        if method in ("PATCH", "PUT", "DELETE") and _RECORD_PATH_RE.match(path):
            update_job(job_id, progress_message=f"Verifying record exists: {path}")
            from common.fusion_client import create_fusion_client_from_request

            preflight = create_fusion_client_from_request(
                fusion_base_url=request.fusion_base_url,
                fusion_username=request.fusion_username or "",
                fusion_password=request.fusion_password or "",
                fusion_auth_token=request.fusion_auth_token or "",
                read_only=True,
            )
            if preflight is not None:
                try:
                    preflight.get(path)
                    precheck_note = "Target record verified to exist."
                except Exception as exc:
                    preflight.close()
                    update_job(
                        job_id,
                        status=JobStatus.COMPLETED,
                        progress_message="Proposal rejected (target not found)",
                        result={
                            "proposal": None,
                            "commentary": (
                                f"Target record at {path} could not be fetched ({exc}). "
                                "The action was NOT proposed because it would fail. Check the record key."
                            ),
                        },
                    )
                    return
                preflight.close()

        # Normalize for the dashboard
        proposal = {
            "method": method,
            "resource_path": path,
            "payload": proposal_holder.get("payload"),
            "query_params": proposal_holder.get("query_params"),
            "summary": proposal_holder.get("summary", ""),
            "risk": proposal_holder.get("risk", "medium"),
        }

        update_job(
            job_id,
            status=JobStatus.COMPLETED,
            progress_message="Proposal ready for review",
            result={"proposal": proposal, "commentary": commentary, "precheck": precheck_note},
        )

    except Exception:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=traceback.format_exc(),
            progress_message="Propose failed",
        )


def _run_execute_pipeline(job_id: str, request: ExecuteRequest) -> None:
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Connecting to Fusion")

        from common.fusion_client import create_fusion_client_from_request

        fusion = create_fusion_client_from_request(
            fusion_base_url=request.fusion_base_url,
            fusion_username=request.fusion_username or "",
            fusion_password=request.fusion_password or "",
            fusion_auth_token=request.fusion_auth_token or "",
            read_only=False,  # writes enabled for execute
        )
        if fusion is None:
            update_job(
                job_id,
                status=JobStatus.FAILED,
                error="No Fusion connection — set fusion_base_url + credentials.",
                progress_message="Missing Fusion connection",
            )
            return

        plan = request.plan
        method = plan.method
        path = plan.resource_path
        payload = plan.payload or {}

        update_job(job_id, progress_message=f"Executing {method} {path}")

        try:
            if method == "POST":
                response = fusion.post(path, json_body=payload)
            elif method == "PUT":
                response = fusion.put(path, json_body=payload)
            elif method == "PATCH":
                response = fusion.patch(path, json_body=payload)
            elif method == "DELETE":
                response = fusion.delete(path)
            else:
                raise ValueError(f"unsupported method: {method}")
        finally:
            fusion.close()

        update_job(
            job_id,
            status=JobStatus.COMPLETED,
            progress_message="Action executed",
            result={
                "plan": plan.model_dump(),
                "response": response,
            },
        )

    except Exception:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=traceback.format_exc(),
            progress_message="Execute failed",
        )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/propose")
async def propose_action(request: ProposeRequest) -> dict:
    job = create_job(agent_type="action_propose")
    thread = threading.Thread(target=_run_propose_pipeline, args=(job.id, request), daemon=True)
    thread.start()
    return {"job_id": job.id, "status": job.status.value}


@router.post("/execute")
async def execute_action(request: ExecuteRequest) -> dict:
    job = create_job(agent_type="action_execute")
    thread = threading.Thread(target=_run_execute_pipeline, args=(job.id, request), daemon=True)
    thread.start()
    return {"job_id": job.id, "status": job.status.value}
