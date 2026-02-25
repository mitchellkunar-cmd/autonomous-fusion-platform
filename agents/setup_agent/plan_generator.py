"""Generate complete implementation plans for complex setup operations."""

from __future__ import annotations

import json
import re

from otbi_agent.gateway_client import GatewayClient
from setup_agent.dependency_engine import DependencyEngine
from setup_agent.payload_generator import PayloadGenerator
from setup_agent.schemas import (
    ImplementationPlan,
    PlanStep,
    ResolvedTask,
    ResolverResult,
    RestPayload,
)
from setup_agent.setup_knowledge_base import SetupKnowledgeBase

_SYSTEM_PROMPT = """\
You are an Oracle Fusion Cloud implementation planning expert.

Generate a detailed implementation plan for the following setup request. For each step, \
provide the REST API payload, expected result, and rollback approach.

Available tasks and their details:
{task_details}

Resolved tasks and extracted parameters:
{resolved_json}

User's original instruction:
{instruction}

Return a JSON object with exactly these fields:
- "plan_name": short name for the plan
- "description": description of what the plan accomplishes
- "steps": array of step objects, each with:
  - "step_number": sequential step number
  - "task_id": the task ID
  - "task_name": the task name
  - "description": what this step does
  - "rest_payload": object with task_id, task_name, http_method, endpoint, payload, description
  - "expected_result": what success looks like
  - "rollback_approach": how to undo this step if needed
  - "dependencies_met": true if all dependencies are satisfied by prior steps
- "total_api_calls": total number of API calls
- "estimated_modules": list of module names involved
- "warnings": any warnings or risks

IMPORTANT:
- Steps MUST be in dependency order — prerequisites before dependents
- Every required parameter must have a value in the payload
- Use placeholder syntax like {{step_N_OrganizationId}} for values from prior step responses
- Rollback should describe how to disable or delete the created configuration
- This is ALWAYS a dry-run plan — no changes are executed

Return ONLY the JSON object. No markdown fences, no explanation outside the JSON.
"""


class PlanGenerator:
    """Generates implementation plans for complex setup operations."""

    def __init__(
        self,
        client: GatewayClient,
        kb: SetupKnowledgeBase,
    ) -> None:
        self._client = client
        self._kb = kb
        self._dep_engine = DependencyEngine(kb)
        self._payload_gen = PayloadGenerator(client, kb)

    def generate_plan(
        self,
        instruction: str,
        resolved: ResolverResult,
    ) -> ImplementationPlan:
        """Generate a full implementation plan via LLM for complex scenarios."""
        # Build task details for all involved tasks
        task_details_parts: list[str] = []
        for task in resolved.tasks:
            detail = self._kb.get_task_detail(task.task_id)
            task_details_parts.append(detail)

        system = _SYSTEM_PROMPT.format(
            task_details="\n\n".join(task_details_parts),
            resolved_json=json.dumps(resolved.model_dump(), indent=2),
            instruction=instruction,
        )

        response = self._client.send_message(system=system, user_message=instruction, max_tokens=8192)
        text = self._client.extract_text(response)
        plan = self._parse(text)
        plan.dry_run = True
        return plan

    def generate_simple_plan(
        self,
        instruction: str,
        resolved: ResolverResult,
    ) -> ImplementationPlan:
        """Generate a plan deterministically without an LLM call, for simple scenarios."""
        execution_order = self._dep_engine.build_execution_order(resolved.dependency_chain)

        steps: list[PlanStep] = []
        modules: set[str] = set()

        for step_num, task_id in enumerate(execution_order, 1):
            kb_task = self._kb.find_task(task_id)
            if kb_task is None:
                continue

            module = self._kb.get_task_module(task_id)
            if module:
                modules.add(module)

            # Find resolved params for this task
            params: dict = {}
            for rt in resolved.tasks:
                if rt.task_id == task_id:
                    params = dict(rt.extracted_params)
                    break

            payload = self._payload_gen.generate_from_params(task_id, params)

            steps.append(PlanStep(
                step_number=step_num,
                task_id=task_id,
                task_name=kb_task.task_name,
                description=kb_task.description,
                rest_payload=payload,
                expected_result=f"Successfully created/configured {kb_task.task_name}",
                rollback_approach=f"Delete or disable the {kb_task.task_name} configuration",
                dependencies_met=True,
            ))

        return ImplementationPlan(
            plan_name=f"Setup Plan: {instruction[:60]}",
            description=f"Implementation plan for: {instruction}",
            steps=steps,
            total_api_calls=len(steps),
            estimated_modules=sorted(modules),
            dry_run=True,
        )

    @staticmethod
    def _parse(text: str) -> ImplementationPlan:
        cleaned = text.strip()
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1).strip()
        data = json.loads(cleaned)
        return ImplementationPlan.model_validate(data)
