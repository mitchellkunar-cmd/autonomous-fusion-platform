"""Generate comprehensive test plans for complex multi-step operations."""

from __future__ import annotations

import json
import re

from otbi_agent.gateway_client import GatewayClient
from test_agent.schemas import (
    TestCase,
    TestPlan,
    TestPlanStep,
    TestType,
)

_SYSTEM_PROMPT = """\
You are an Oracle Fusion Cloud test automation expert.

Given a setup implementation plan, generate a comprehensive validation test plan. \
For each step in the implementation plan, generate one or more test cases that verify \
the configuration was created correctly.

Implementation plan:
{plan_json}

Generate a JSON object with these fields:
- "plan_name": name for the validation test plan
- "description": what this test plan validates
- "steps": array of test steps, each with:
  - "step_number": sequential number
  - "test_id": unique test ID (e.g., "SETUP_INV_ORG_EXISTS")
  - "test_name": human-readable test name
  - "description": what this test verifies
  - "endpoint": REST API endpoint to query (GET only)
  - "query_params": dict of query parameters to filter results
  - "expected_values": dict of field name -> expected value
  - "pass_criteria": human-readable pass/fail description
  - "rationale": why this test is needed
- "total_tests": total count
- "estimated_modules": list of modules

IMPORTANT:
- Tests MUST be in dependency order — verify prerequisites before dependents
- Only use GET endpoints — never generate POST/PUT/DELETE test steps
- Include field-level value checks, not just existence checks
- For each configuration, verify at least the key identifying fields

Return ONLY the JSON object.
"""


class TestPlanGenerator:
    """Generates test plans from implementation plans via LLM or deterministic logic."""

    def __init__(self, client: GatewayClient) -> None:
        self._client = client

    def generate_from_setup_plan(self, plan: dict) -> TestPlan:
        """Generate a test plan from a setup agent ImplementationPlan via LLM."""
        system = _SYSTEM_PROMPT.format(plan_json=json.dumps(plan, indent=2))

        response = self._client.send_message(
            system=system,
            user_message="Generate a validation test plan for this implementation plan.",
            max_tokens=8192,
        )
        text = self._client.extract_text(response)
        return self._parse(text)

    def generate_simple(self, plan: dict) -> TestPlan:
        """Generate a test plan deterministically without LLM."""
        steps_data = plan.get("steps", [])
        test_steps: list[TestPlanStep] = []
        modules: set[str] = set()

        for i, step in enumerate(steps_data):
            task_id = step.get("task_id", "UNKNOWN")
            task_name = step.get("task_name", task_id)
            payload_data = step.get("rest_payload", {})
            endpoint = payload_data.get("endpoint", "")
            payload_body = payload_data.get("payload", {})

            # Extract verifiable fields
            expected = {}
            query_params: dict[str, str] = {}
            for key, val in payload_body.items():
                if isinstance(val, str) and "{{" in val:
                    continue
                expected[key] = val
                if any(kw in key.lower() for kw in ("code", "name")) and isinstance(val, str):
                    query_params.setdefault("q", "")
                    sep = ";" if query_params["q"] else ""
                    query_params["q"] += f"{sep}{key}='{val}'"

            tc = TestCase(
                test_id=f"SETUP_{task_id}_EXISTS",
                test_name=f"Verify {task_name} was created",
                test_type=TestType.SETUP_CONFIG,
                description=f"Query {endpoint} to verify {task_name}",
                endpoint=endpoint,
                query_params=query_params,
                expected_values=expected,
                pass_criteria=f"{task_name} exists with expected values",
            )
            test_steps.append(TestPlanStep(
                step_number=i + 1,
                test_case=tc,
                rationale=step.get("description", f"Verify step {i + 1}"),
            ))

        for mod in plan.get("estimated_modules", []):
            modules.add(mod)

        return TestPlan(
            plan_name=f"Validation: {plan.get('plan_name', 'Setup Plan')}",
            description=f"Validation tests for: {plan.get('description', '')}",
            source_type=TestType.SETUP_CONFIG,
            steps=test_steps,
            total_tests=len(test_steps),
            estimated_modules=sorted(modules),
        )

    @staticmethod
    def _parse(text: str) -> TestPlan:
        cleaned = text.strip()
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1).strip()
        data = json.loads(cleaned)

        # Convert raw JSON to TestPlan
        steps: list[TestPlanStep] = []
        for s in data.get("steps", []):
            tc = TestCase(
                test_id=s.get("test_id", "UNKNOWN"),
                test_name=s.get("test_name", ""),
                test_type=TestType.SETUP_CONFIG,
                description=s.get("description", ""),
                endpoint=s.get("endpoint", ""),
                query_params=s.get("query_params", {}),
                expected_values=s.get("expected_values", {}),
                pass_criteria=s.get("pass_criteria", ""),
            )
            steps.append(TestPlanStep(
                step_number=s.get("step_number", 0),
                test_case=tc,
                rationale=s.get("rationale", ""),
            ))

        return TestPlan(
            plan_name=data.get("plan_name", "Test Plan"),
            description=data.get("description", ""),
            source_type=TestType.SETUP_CONFIG,
            steps=steps,
            total_tests=data.get("total_tests", len(steps)),
            estimated_modules=data.get("estimated_modules", []),
        )
