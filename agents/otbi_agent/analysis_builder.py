"""Build a structured OTBI analysis definition from a resolved subject area."""

from __future__ import annotations

import json
import re

from knowledge_base import KnowledgeBase
from otbi_agent.gateway_client import GatewayClient
from otbi_agent.schemas import AnalysisDefinition, ResolverResult

_SYSTEM_PROMPT_TEMPLATE = """\
You are an Oracle Fusion OTBI analysis builder. Given a user's analytics request and \
a resolved subject area with its column catalog, produce a complete OTBI analysis definition.

## Target Subject Area

ID: {subject_area_id}
Display Name: {subject_area_display_name}

## Available Columns

{column_catalog}

## Common Filters

{common_filters}

## OTBI Expression Reference

- Date arithmetic: TIMESTAMPADD(SQL_TSI_DAY, -N, CURRENT_DATE)
- Current date: CURRENT_DATE
- Conditional: CASE WHEN <col> = 'X' THEN 'Y' ELSE 'Z' END
- Filter operators: =, <>, >, >=, <, <=, BETWEEN, IN, LIKE, IS NULL, IS NOT NULL
- Aggregations: SUM, COUNT, AVG, MIN, MAX, COUNT_DISTINCT

## Response Format

Respond with ONLY a JSON object (no markdown fences, no commentary):

{{
  "subject_area": "<full subject area ID>",
  "subject_area_display_name": "<display name>",
  "columns": [
    {{"name": "<col>", "display_name": "<label>", "formula": null, "aggregation": null}}
  ],
  "filters": [
    {{"column": "<col>", "operator": "<op>", "values": ["v1"]}}
  ],
  "sorting": [
    {{"column": "<col>", "direction": "ASC|DESC"}}
  ],
  "grouping": ["<col1>"],
  "description": "<one-sentence summary of the analysis>"
}}

Rules:
- Use column names from the catalog above when possible.
- If you need a column not listed, use your Oracle Fusion knowledge — include it anyway.
- For date-range filters use OTBI expressions (TIMESTAMPADD, CURRENT_DATE).
- Include reasonable sorting (most important metric DESC).
- Group by any non-aggregated dimension columns.
"""


class AnalysisBuilder:
    """Second LLM call: resolved subject area + full column details → analysis definition."""

    def __init__(self, client: GatewayClient, kb: KnowledgeBase) -> None:
        self.client = client
        self.kb = kb

    def build(self, query: str, resolved: ResolverResult) -> AnalysisDefinition:
        """Produce a complete OTBI analysis definition."""
        subject_area = self.kb.find_subject_area(resolved.subject_area_id)

        column_catalog = self._format_columns(subject_area)
        common_filters = self._format_filters(subject_area)

        system = _SYSTEM_PROMPT_TEMPLATE.format(
            subject_area_id=resolved.subject_area_id,
            subject_area_display_name=resolved.subject_area_display_name,
            column_catalog=column_catalog,
            common_filters=common_filters,
        )

        user_msg = (
            f"Original request: {query}\n\n"
            f"Resolver picked columns: {', '.join(resolved.relevant_columns)}\n"
            f"Reasoning: {resolved.reasoning}"
        )

        response = self.client.send_message(system=system, user_message=user_msg)
        text = self.client.extract_text(response)
        return self._parse_response(text)

    @staticmethod
    def _format_columns(subject_area) -> str:  # noqa: ANN001
        if subject_area is None:
            return "(Subject area not in knowledge base — use your Oracle Fusion knowledge)"
        lines: list[str] = []
        for col in subject_area.columns:
            lines.append(
                f"- {col.name} ({col.data_type.value}) — {col.display_name}: {col.description}"
            )
        return "\n".join(lines) or "(no columns defined)"

    @staticmethod
    def _format_filters(subject_area) -> str:  # noqa: ANN001
        if subject_area is None:
            return "(none)"
        lines: list[str] = []
        for f in subject_area.common_filters:
            vals = ", ".join(f.typical_values) if f.typical_values else "<user-specified>"
            lines.append(f"- {f.column} {f.operator} {vals}")
        return "\n".join(lines) or "(none)"

    @staticmethod
    def _parse_response(text: str) -> AnalysisDefinition:
        """Extract JSON from Claude's response and validate."""
        cleaned = text.strip()
        m = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL)
        if m:
            cleaned = m.group(1).strip()

        data = json.loads(cleaned)
        return AnalysisDefinition.model_validate(data)
