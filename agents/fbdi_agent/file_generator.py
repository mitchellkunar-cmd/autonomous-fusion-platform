"""LLM call 2: Generate FBDI file data from a resolved template and natural language request."""

from __future__ import annotations

import json
import re

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.schemas import (
    CellValue,
    FbdiFileDefinition,
    ResolverResult,
    RowData,
    SheetData,
)
from otbi_agent.gateway_client import GatewayClient

_SYSTEM_PROMPT = """\
You are an Oracle Fusion Cloud FBDI (File Based Data Import) data generation expert.

The user wants to create an FBDI import file. The template has been identified.

{template_detail}

FBDI FORMAT RULES:
- Dates must be in YYYY/MM/DD format
- VARCHAR fields must respect max_length constraints
- NUMBER fields must be plain numbers (no currency symbols or commas)
- All required columns MUST have values
- Control columns (like IMPORT_STATUS) are added automatically — do NOT include them

Generate data based on the user's request. Return a JSON object with exactly these fields:
- "template_id": the template ID
- "template_display_name": the display name
- "sheets": array of sheet objects, each with:
  - "sheet_name": exact sheet name from the template
  - "headers": array of column names to include (must match column names from the template)
  - "rows": array of row objects, each with:
    - "cells": array of cell objects, each with "column" (column name) and "value" (string value)
  - "control_columns": object mapping control column names to default values (e.g. {{"IMPORT_STATUS": "NEW"}})
- "description": brief description of the generated data
- "warnings": array of any warnings about data quality or missing information

Only include columns that are relevant to the user's request, but ALWAYS include all required columns.
Use common defaults from the template when the user doesn't specify values.
Generate realistic, consistent data that matches the user's description.

Return ONLY the JSON object. No markdown fences, no explanation outside the JSON.
"""


class FileGenerator:
    """Generates FBDI file data from a natural language request and resolved template."""

    def __init__(self, client: GatewayClient, kb: FbdiKnowledgeBase) -> None:
        self._client = client
        self._kb = kb

    def generate(self, query: str, resolved: ResolverResult) -> FbdiFileDefinition:
        detail = self._kb.get_template_detail(resolved.template_id)
        system = _SYSTEM_PROMPT.format(template_detail=detail)

        user_msg = (
            f"Template: {resolved.template_id} ({resolved.template_display_name})\n"
            f"Relevant sheets: {', '.join(resolved.relevant_sheets)}\n\n"
            f"User request: {query}"
        )

        response = self._client.send_message(system=system, user_message=user_msg)
        text = self._client.extract_text(response)
        return self._parse(text)

    @staticmethod
    def _parse(text: str) -> FbdiFileDefinition:
        cleaned = text.strip()
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1).strip()
        data = json.loads(cleaned)

        # Normalize rows: ensure cells are CellValue objects
        for sheet in data.get("sheets", []):
            normalized_rows = []
            for row in sheet.get("rows", []):
                if isinstance(row, dict) and "cells" in row:
                    normalized_rows.append(row)
                else:
                    # Handle flat dict format: {"col1": "val1", "col2": "val2"}
                    cells = [{"column": k, "value": str(v)} for k, v in row.items()]
                    normalized_rows.append({"cells": cells})
            sheet["rows"] = normalized_rows

        return FbdiFileDefinition.model_validate(data)
