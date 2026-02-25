"""LLM call 1: Resolve setup tasks from a natural language instruction."""

from __future__ import annotations

import json
import re

from otbi_agent.gateway_client import GatewayClient
from setup_agent.schemas import ResolvedTask, ResolverResult
from setup_agent.setup_knowledge_base import SetupKnowledgeBase

_SYSTEM_PROMPT = """\
You are an Oracle Fusion Cloud setup configuration expert.

Given a user's natural language instruction, determine which setup tasks are needed and \
extract the parameter values from the instruction.

Here is the full catalog of available setup tasks:

{kb_summary}

Return a JSON object with exactly these fields:
- "tasks": array of task objects, each with:
  - "task_id": exact task_id from the catalog
  - "task_name": display name of the task
  - "module": module name the task belongs to
  - "extracted_params": object mapping parameter names to values extracted from the instruction
  - "reasoning": brief explanation of why this task is needed
- "dependency_chain": array of task_ids in the order they must execute (dependencies first)
- "confidence": number between 0 and 1
- "reasoning": overall explanation of the plan

IMPORTANT:
- Include ALL tasks needed to fulfill the request, including prerequisite tasks
- The dependency_chain MUST be in topological order — dependencies before dependents
- Extract parameter values from the user's instruction where possible
- For parameters not mentioned, leave them out of extracted_params
- If a task requires a parent resource ID (like OrganizationId), note it needs to be \
obtained from a prior task's response

Return ONLY the JSON object. No markdown fences, no explanation outside the JSON.
"""


class TaskResolver:
    """Resolves a natural language instruction to one or more setup tasks."""

    def __init__(self, client: GatewayClient, kb: SetupKnowledgeBase) -> None:
        self._client = client
        self._kb = kb

    def resolve(self, instruction: str) -> ResolverResult:
        summary = self._kb.get_task_summary()
        system = _SYSTEM_PROMPT.format(kb_summary=summary)

        response = self._client.send_message(system=system, user_message=instruction)
        text = self._client.extract_text(response)
        return self._parse(text)

    @staticmethod
    def _parse(text: str) -> ResolverResult:
        cleaned = text.strip()
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1).strip()
        data = json.loads(cleaned)
        return ResolverResult.model_validate(data)
