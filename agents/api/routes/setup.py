"""Setup agent endpoint — generates Fusion setup plans from instructions."""

from __future__ import annotations

import json
import logging
import re
import threading
import traceback

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, update_job
from common.schemas import FusionCredentialsMixin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/agents", tags=["setup"], dependencies=[Depends(require_api_key)])

# ── Query-mode detection ─────────────────────────────────────────────
# Maps user-friendly resource names to Fusion REST GET endpoints.
# When the user asks to "show / list / get" one of these, the setup agent
# skips the full plan-generation pipeline and does a direct GET instead.

_QUERY_ENDPOINTS: dict[str, str] = {
    # SCM / Inventory
    "inventory organizations": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
    "inventory orgs": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
    "subinventories": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
    "item classes": "/fscmRestApi/resources/11.13.18.05/itemClasses",
    "item templates": "/fscmRestApi/resources/11.13.18.05/itemTemplates",
    "units of measure": "/fscmRestApi/resources/11.13.18.05/unitsOfMeasure",
    "uom": "/fscmRestApi/resources/11.13.18.05/unitsOfMeasure",
    "material statuses": "/fscmRestApi/resources/11.13.18.05/materialStatuses",
    "items": "/fscmRestApi/resources/11.13.18.05/items",
    "cost organizations": "/fscmRestApi/resources/11.13.18.05/costOrganizations",
    "receiving parameters": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
    # ERP Common
    "business units": "/fscmRestApi/resources/11.13.18.05/businessUnits",
    "legal entities": "/fscmRestApi/resources/11.13.18.05/legalEntities",
    "lookups": "/fscmRestApi/resources/11.13.18.05/lookups",
    "value sets": "/fscmRestApi/resources/11.13.18.05/valueSets",
    "locations": "/fscmRestApi/resources/11.13.18.05/locations",
    "enterprise": "/fscmRestApi/resources/11.13.18.05/enterpriseInformation",
    # Financials
    "ledgers": "/fscmRestApi/resources/11.13.18.05/ledgers",
    "journals": "/fscmRestApi/resources/11.13.18.05/journals",
    "chart of accounts": "/fscmRestApi/resources/11.13.18.05/chartOfAccountsInstances",
    "bank accounts": "/fscmRestApi/resources/11.13.18.05/cashBankAccounts",
    "accounting periods": "/fscmRestApi/resources/11.13.18.05/accountingPeriods",
    "suppliers": "/fscmRestApi/resources/11.13.18.05/suppliers",
    "customers": "/fscmRestApi/resources/11.13.18.05/customers",
    "purchase orders": "/fscmRestApi/resources/11.13.18.05/purchaseOrders",
    "sales orders": "/fscmRestApi/resources/11.13.18.05/salesOrders",
    # HCM Core
    "departments": "/hcmRestApi/resources/11.13.18.05/departments",
    "jobs": "/hcmRestApi/resources/11.13.18.05/jobs",
    "positions": "/hcmRestApi/resources/11.13.18.05/positions",
    "grades": "/hcmRestApi/resources/11.13.18.05/grades",
    "workers": "/hcmRestApi/resources/11.13.18.05/workers",
    "assignments": "/hcmRestApi/resources/11.13.18.05/assignments",
    "person types": "/hcmRestApi/resources/11.13.18.05/personTypes",
    "work relationships": "/hcmRestApi/resources/11.13.18.05/workRelationships",
    "employments": "/hcmRestApi/resources/11.13.18.05/emps",
    # HCM Payroll
    "payrolls": "/hcmRestApi/resources/11.13.18.05/payrolls",
    "elements": "/hcmRestApi/resources/11.13.18.05/elements",
    "salaries": "/hcmRestApi/resources/11.13.18.05/salaries",
    # HCM Absence
    "absence types": "/hcmRestApi/resources/11.13.18.05/absenceTypes",
    "absences": "/hcmRestApi/resources/11.13.18.05/absences",
    # HCM Talent
    "goals": "/hcmRestApi/resources/11.13.18.05/goals",
    "performance documents": "/hcmRestApi/resources/11.13.18.05/performanceDocuments",
    # Tax
    "tax regimes": "/fscmRestApi/resources/11.13.18.05/taxRegimes",
    "tax rates": "/fscmRestApi/resources/11.13.18.05/taxRates",
}

_QUERY_VERBS = re.compile(
    r"\b(show|list|get|fetch|retrieve|display|view|what are|find|query|pull)\b",
    re.IGNORECASE,
)


def _detect_query(instruction: str) -> str | None:
    """Return a Fusion REST GET endpoint if *instruction* is a read query, else None."""
    if not _QUERY_VERBS.search(instruction):
        return None
    lower = instruction.lower()
    for resource, endpoint in _QUERY_ENDPOINTS.items():
        if resource in lower:
            return endpoint
    return None


class SetupRequest(FusionCredentialsMixin):
    instruction: str
    simple: bool = False
    dry_run: bool = False  # Default: execute. Set True for plan-only.
    gateway_url: str | None = Field(default=None, description="Override the default gateway URL")


def _run_setup_pipeline(job_id: str, request: SetupRequest) -> None:
    """Execute the setup agent pipeline in a background thread."""
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Initialising gateway client")

        from otbi_agent.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        client = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key, user_id="setup-agent")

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
            # ── Fast path: direct GET for query instructions ──────────
            query_endpoint = _detect_query(request.instruction)
            if query_endpoint and fusion is not None and not request.dry_run:
                update_job(job_id, progress_message=f"Querying Fusion: GET {query_endpoint}")
                try:
                    resp = fusion.get(query_endpoint)
                except Exception as exc:
                    update_job(
                        job_id,
                        status=JobStatus.FAILED,
                        error=f"Fusion query failed: {exc}",
                        progress_message="Query failed",
                    )
                    return

                execution_results = [{
                    "step": 1,
                    "task_name": f"GET {query_endpoint}",
                    "endpoint": query_endpoint,
                    "method": "GET",
                    "status": "success",
                    "response": resp,
                }]

                update_job(job_id, progress_message="Summarizing results")
                summary_prompt = (
                    f"The user asked: {request.instruction}\n\n"
                    f"Here are the results from Oracle Fusion (GET {query_endpoint}):\n\n"
                    f"{json.dumps(execution_results, indent=2, default=str)}\n\n"
                    "Summarize these results in a clear, readable format. "
                    "Use tables or bullet points where appropriate. "
                    "Focus on the actual data — names, codes, descriptions, counts. "
                    "If the response contains an 'items' array, present every item."
                )
                summary_response = client.send_message(
                    system="You are a helpful Oracle Fusion Cloud assistant. Format API results into clear, readable summaries.",
                    user_message=summary_prompt,
                )
                summary = client.extract_text(summary_response)

                result = {
                    "summary": summary,
                    "execution_results": execution_results,
                    "query_mode": True,
                }
                update_job(job_id, status=JobStatus.COMPLETED, result=result, progress_message="Done")
                return

            # ── Standard path: plan generation + optional execution ───
            update_job(job_id, progress_message="Resolving tasks")

            from setup_agent.task_resolver import TaskResolver
            from setup_agent.setup_knowledge_base import SetupKnowledgeBase
            from setup_agent.dependency_engine import DependencyEngine
            from setup_agent.plan_generator import PlanGenerator
            from setup_agent.validator import SetupValidator

            kb = SetupKnowledgeBase()
            resolver = TaskResolver(client, kb)
            resolved = resolver.resolve(request.instruction)
            update_job(job_id, progress_message="Building dependency graph")

            engine = DependencyEngine(kb)
            task_ids = [t.task_id for t in resolved.tasks]
            execution_order = engine.build_execution_order(task_ids)
            update_job(job_id, progress_message="Generating setup plan")

            generator = PlanGenerator(client, kb)
            if request.simple:
                plan = generator.generate_simple_plan(request.instruction, resolved)
            else:
                plan = generator.generate_plan(request.instruction, resolved)
            update_job(job_id, progress_message="Validating plan")

            validator = SetupValidator(kb)
            validation = validator.validate_plan(plan)

            plan_dict = plan if isinstance(plan, dict) else plan.model_dump()
            is_dry_run = request.dry_run

            if fusion is not None and not is_dry_run:
                update_job(job_id, progress_message="Executing plan against Fusion")
                execution_results = []
                for step in (plan.steps if hasattr(plan, "steps") else plan_dict.get("steps", [])):
                    rp = step.rest_payload if hasattr(step, "rest_payload") else step.get("rest_payload", {})
                    method = (rp.http_method if hasattr(rp, "http_method") else rp.get("http_method", "GET")).upper()
                    endpoint = rp.endpoint if hasattr(rp, "endpoint") else rp.get("endpoint", "")
                    payload = rp.payload if hasattr(rp, "payload") else rp.get("payload", {})

                    step_result = {
                        "step": step.step_number if hasattr(step, "step_number") else step.get("step_number"),
                        "task_name": rp.task_name if hasattr(rp, "task_name") else rp.get("task_name", ""),
                        "endpoint": endpoint,
                        "method": method,
                    }
                    try:
                        if method == "GET":
                            resp = fusion.get(endpoint, params=payload if payload else None)
                        elif method == "POST":
                            resp = fusion.post(endpoint, json_body=payload)
                        elif method == "PUT":
                            resp = fusion.put(endpoint, json_body=payload)
                        elif method == "PATCH":
                            resp = fusion.patch(endpoint, json_body=payload)
                        else:
                            resp = fusion.get(endpoint)
                        step_result["status"] = "success"
                        step_result["response"] = resp
                    except Exception as exc:
                        step_result["status"] = "error"
                        step_result["error"] = str(exc)
                    execution_results.append(step_result)

                # Send results through gateway for Claude to summarize
                update_job(job_id, progress_message="Summarizing results")
                summary_prompt = (
                    f"The user asked: {request.instruction}\n\n"
                    f"Here are the results from Oracle Fusion:\n\n"
                    f"{json.dumps(execution_results, indent=2, default=str)}\n\n"
                    "Summarize these results in a clear, readable format. "
                    "Use tables or bullet points where appropriate. "
                    "Focus on the actual data — names, codes, descriptions, counts."
                )
                summary_response = client.send_message(
                    system="You are a helpful Oracle Fusion Cloud assistant. Format API results into clear, readable summaries.",
                    user_message=summary_prompt,
                )
                summary = client.extract_text(summary_response)

                result = {
                    "summary": summary,
                    "execution_results": execution_results,
                    "plan": plan_dict,
                    "execution_order": execution_order,
                }
            else:
                # Dry run or no Fusion connection — return plan only
                result = {
                    "plan": plan_dict,
                    "validation": validation if isinstance(validation, dict) else validation.model_dump(),
                    "execution_order": execution_order,
                    "dry_run": True,
                }

            update_job(job_id, status=JobStatus.COMPLETED, result=result, progress_message="Done")
        finally:
            client.close()
            if fusion is not None:
                fusion.close()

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
