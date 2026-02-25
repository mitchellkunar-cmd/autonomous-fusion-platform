"""LLM call 1: Resolve the correct FBDI template from a natural language request."""

from __future__ import annotations

import json
import re

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.schemas import ResolverResult
from otbi_agent.gateway_client import GatewayClient

_SYSTEM_PROMPT = """\
You are an Oracle Fusion Cloud FBDI (File Based Data Import) expert.

Given a user's natural language request, determine which FBDI template they need.

Here is the full catalog of available FBDI templates:

{kb_summary}

Return a JSON object with exactly these fields:
- "module": the module name (financials, scm, hcm, ppm)
- "template_id": the exact template_id from the catalog
- "template_display_name": the display name of the template
- "relevant_sheets": list of sheet names that apply to the request
- "reasoning": brief explanation of why this template was chosen
- "confidence": number between 0 and 1

If the request is ambiguous between multiple templates, pick the best match and explain \
in reasoning. If no template matches, still return your best guess with low confidence.

Return ONLY the JSON object. No markdown fences, no explanation outside the JSON.
"""


class TemplateResolver:
    """Resolves a natural language request to an FBDI template via the gateway."""

    def __init__(self, client: GatewayClient, kb: FbdiKnowledgeBase) -> None:
        self._client = client
        self._kb = kb

    def resolve(self, query: str) -> ResolverResult:
        summary = self._kb.get_template_summary()
        system = _SYSTEM_PROMPT.format(kb_summary=summary)

        response = self._client.send_message(system=system, user_message=query)
        text = self._client.extract_text(response)
        return self._parse(text)

    @staticmethod
    def _parse(text: str) -> ResolverResult:
        cleaned = text.strip()
        # Strip markdown code fences if present
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1).strip()
        data = json.loads(cleaned)
        return ResolverResult.model_validate(data)
