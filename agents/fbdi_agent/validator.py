"""Validate FBDI file definitions against the knowledge base."""

from __future__ import annotations

import re

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.schemas import FbdiDataType, FbdiFileDefinition, ValidationResult


class FbdiValidator:
    """Validates an FbdiFileDefinition against the FBDI knowledge base."""

    def __init__(self, kb: FbdiKnowledgeBase) -> None:
        self._kb = kb

    def validate(self, file_def: FbdiFileDefinition) -> ValidationResult:
        warnings: list[str] = []
        errors: list[str] = []
        missing_required: dict[str, list[str]] = {}
        unknown_columns: dict[str, list[str]] = {}
        type_mismatches: list[str] = []

        tmpl = self._kb.find_template(file_def.template_id)
        if tmpl is None:
            errors.append(f"Template '{file_def.template_id}' not found in knowledge base")
            return ValidationResult(
                valid=False,
                warnings=warnings,
                errors=errors,
                missing_required=missing_required,
                unknown_columns=unknown_columns,
                type_mismatches=type_mismatches,
            )

        for sheet_data in file_def.sheets:
            kb_sheet = self._kb.find_sheet(file_def.template_id, sheet_data.sheet_name)
            if kb_sheet is None:
                errors.append(f"Sheet '{sheet_data.sheet_name}' not found in template '{file_def.template_id}'")
                continue

            # Check for unknown columns
            known_cols = {col.name for col in kb_sheet.columns}
            sheet_unknown: list[str] = []
            for header in sheet_data.headers:
                if header not in known_cols and header not in kb_sheet.control_columns:
                    sheet_unknown.append(header)
            if sheet_unknown:
                unknown_columns[sheet_data.sheet_name] = sheet_unknown
                warnings.append(
                    f"Sheet '{sheet_data.sheet_name}': unknown columns {sheet_unknown}"
                )

            # Check required columns are present in every row
            required_cols = {col.name for col in kb_sheet.columns if col.required}
            sheet_missing: set[str] = set()
            for row in sheet_data.rows:
                row_cols = {cell.column for cell in row.cells if cell.value}
                missing = required_cols - row_cols
                sheet_missing.update(missing)
            if sheet_missing:
                missing_required[sheet_data.sheet_name] = sorted(sheet_missing)
                errors.append(
                    f"Sheet '{sheet_data.sheet_name}': missing required columns {sorted(sheet_missing)}"
                )

            # Validate data types
            col_types = {col.name: col for col in kb_sheet.columns}
            for row in sheet_data.rows:
                for cell in row.cells:
                    col_def = col_types.get(cell.column)
                    if col_def is None:
                        continue
                    mismatch = self._check_type(cell.column, cell.value, col_def.data_type, col_def.max_length)
                    if mismatch:
                        type_mismatches.append(mismatch)

        valid = len(errors) == 0 and len(type_mismatches) == 0
        return ValidationResult(
            valid=valid,
            warnings=warnings,
            errors=errors,
            missing_required=missing_required,
            unknown_columns=unknown_columns,
            type_mismatches=type_mismatches,
        )

    @staticmethod
    def _check_type(
        column: str, value: str, data_type: FbdiDataType, max_length: int | None
    ) -> str | None:
        if not value:
            return None

        if data_type == FbdiDataType.NUMBER:
            try:
                float(value.replace(",", ""))
            except ValueError:
                return f"Column '{column}': value '{value}' is not a valid number"

        elif data_type == FbdiDataType.DATE:
            if not re.match(r"^\d{4}/\d{2}/\d{2}$", value):
                return f"Column '{column}': value '{value}' does not match YYYY/MM/DD date format"

        elif data_type == FbdiDataType.TIMESTAMP:
            if not re.match(r"^\d{4}/\d{2}/\d{2}", value):
                return f"Column '{column}': value '{value}' does not start with YYYY/MM/DD"

        if max_length and data_type == FbdiDataType.VARCHAR and len(value) > max_length:
            return f"Column '{column}': value length {len(value)} exceeds max {max_length}"

        return None
