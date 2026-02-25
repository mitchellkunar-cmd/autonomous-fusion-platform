"""Resolve a natural-language query to an OTBI module, subject area, and columns."""

from __future__ import annotations

import json
import re

from knowledge_base import KnowledgeBase
from otbi_agent.gateway_client import GatewayClient
from otbi_agent.schemas import ResolverResult

_SYSTEM_PROMPT_TEMPLATE = """\
You are an Oracle Fusion Cloud OTBI (Oracle Transactional Business Intelligence) expert.

Given a natural-language analytics request, determine:
1. The Oracle Fusion module (e.g. financials, procurement, hcm, scm, ppm, cx).
2. The OTBI subject area ID that best satisfies the request.
3. The columns from that subject area that are relevant.

## Available Subject Areas

{kb_summary}

## Response Format

Respond with ONLY a JSON object (no markdown fences, no commentary):

{{
  "module": "<module_name>",
  "subject_area_id": "<oracle.apps...>",
  "subject_area_display_name": "<display name>",
  "relevant_columns": ["Col1", "Col2", ...],
  "reasoning": "<one sentence explaining why this subject area was chosen>",
  "confidence": <0.0-1.0>
}}

If the request does not clearly map to any known subject area, pick the closest match \
and set confidence below 0.5. Use your Oracle Fusion knowledge — the knowledge base \
may not be exhaustive.
"""


class SubjectAreaResolver:
    """First LLM call: broad KB summary → pick module + subject area."""

    def __init__(self, client: GatewayClient, kb: KnowledgeBase) -> None:
        self.client = client
        self.kb = kb

    def resolve(self, query: str) -> ResolverResult:
        """Determine the best OTBI subject area for *query*."""
        system = _SYSTEM_PROMPT_TEMPLATE.format(kb_summary=self.kb.get_module_summary())
        response = self.client.send_message(system=system, user_message=query)
        text = self.client.extract_text(response)
        return self._parse_response(text)

    @staticmethod
    def _parse_response(text: str) -> ResolverResult:
        """Extract JSON from Claude's response and validate."""
        # Strip markdown code fences if present
        cleaned = text.strip()
        m = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL)
        if m:
            cleaned = m.group(1).strip()

        data = json.loads(cleaned)
        return ResolverResult.model_validate(data)
