"""Generate REST API payloads for Oracle Fusion setup tasks."""

from __future__ import annotations

import json
import re

from otbi_agent.gateway_client import GatewayClient
from setup_agent.schemas import ResolvedTask, RestPayload
from setup_agent.setup_knowledge_base import SetupKnowledgeBase

_SYSTEM_PROMPT = """\
You are an Oracle Fusion Cloud REST API expert.

Generate the exact JSON payload for the following setup task. Use the parameter values \
extracted from the user's request, and fill in sensible defaults for required parameters \
that are missing.

{task_detail}

User's extracted parameters:
{extracted_params}

User's original instruction:
{instruction}

Return a JSON object with exactly these fields:
- "task_id": the task ID
- "task_name": the task name
- "http_method": the HTTP method (POST, PATCH, etc.)
- "endpoint": the REST endpoint with any path parameters replaced with actual values \
(use placeholder like {{OrganizationId}} if the value comes from a prior step)
- "payload": the complete JSON request body with all required fields and any relevant \
optional fields
- "description": brief description of what this API call does

IMPORTANT:
- All required parameters MUST have values in the payload
- Use sensible defaults for optional parameters when they improve the configuration
- Dates should be in ISO format (YYYY-MM-DD)
- Boolean values should be true/false (not strings)
- Do NOT include path parameters in the payload body

Return ONLY the JSON object. No markdown fences, no explanation outside the JSON.
"""


class PayloadGenerator:
    """Generates REST API payloads from resolved tasks and extracted parameters."""

    def __init__(self, client: GatewayClient, kb: SetupKnowledgeBase) -> None:
        self._client = client
        self._kb = kb

    def generate(self, task: ResolvedTask, instruction: str) -> RestPayload:
        """Generate a REST payload for a single resolved task."""
        detail = self._kb.get_task_detail(task.task_id)
        params_str = json.dumps(task.extracted_params, indent=2)

        system = _SYSTEM_PROMPT.format(
            task_detail=detail,
            extracted_params=params_str,
            instruction=instruction,
        )

        response = self._client.send_message(system=system, user_message=instruction)
        text = self._client.extract_text(response)
        return self._parse(text)

    def generate_from_params(self, task_id: str, params: dict) -> RestPayload:
        """Generate a REST payload directly from a task_id and parameter dict, without LLM."""
        kb_task = self._kb.find_task(task_id)
        if kb_task is None:
            raise ValueError(f"Task {task_id} not found in knowledge base")

        # Build payload from required + optional params
        payload: dict = {}
        for p in kb_task.required_params:
            if p.name in params:
                payload[p.name] = _coerce_type(params[p.name], p.type)
            elif p.default is not None:
                payload[p.name] = p.default

        for p in kb_task.optional_params:
            if p.name in params:
                payload[p.name] = _coerce_type(params[p.name], p.type)
            elif p.default is not None:
                payload[p.name] = p.default

        # Resolve endpoint path parameters
        endpoint = kb_task.rest_endpoint
        for key, val in params.items():
            endpoint = endpoint.replace(f"{{{key}}}", str(val))

        # Remove path params from payload body
        path_params = set(re.findall(r"\{(\w+)\}", kb_task.rest_endpoint))
        for pp in path_params:
            payload.pop(pp, None)

        return RestPayload(
            task_id=task_id,
            task_name=kb_task.task_name,
            http_method=kb_task.http_method,
            endpoint=endpoint,
            payload=payload,
            description=kb_task.description,
        )

    @staticmethod
    def _parse(text: str) -> RestPayload:
        cleaned = text.strip()
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1).strip()
        data = json.loads(cleaned)
        return RestPayload.model_validate(data)


def _coerce_type(value, type_name: str):
    """Coerce a value to the expected type."""
    if type_name == "integer":
        return int(value)
    elif type_name == "number":
        return float(value)
    elif type_name == "boolean":
        if isinstance(value, bool):
            return value
        return str(value).lower() in ("true", "1", "yes")
    return str(value)
