"""Validate a generated OTBI analysis against the knowledge base."""

from __future__ import annotations

from knowledge_base import KnowledgeBase
from otbi_agent.schemas import AnalysisDefinition, FilterOperator, ValidationResult


class Validator:
    """Check an analysis definition against the KB.

    Unknown subject areas or columns produce *warnings* (not hard errors)
    because the knowledge base is intentionally non-exhaustive.
    """

    def __init__(self, kb: KnowledgeBase) -> None:
        self.kb = kb

    def validate(self, analysis: AnalysisDefinition) -> ValidationResult:
        warnings: list[str] = []
        unknown_columns: list[str] = []
        unknown_subject_area = False

        # --- Subject area ---
        sa = self.kb.find_subject_area(analysis.subject_area)
        if sa is None:
            unknown_subject_area = True
            warnings.append(
                f"Subject area '{analysis.subject_area}' not found in knowledge base"
            )
        else:
            known_col_names = {c.name for c in sa.columns}

            # --- Analysis columns ---
            for col in analysis.columns:
                if col.name not in known_col_names:
                    unknown_columns.append(col.name)
                    warnings.append(
                        f"Column '{col.name}' not in known columns for {sa.display_name}"
                    )

            # --- Filter columns ---
            for f in analysis.filters:
                if f.column not in known_col_names and f.column not in unknown_columns:
                    unknown_columns.append(f.column)
                    warnings.append(
                        f"Filter column '{f.column}' not in known columns for {sa.display_name}"
                    )

            # --- Sort columns ---
            for s in analysis.sorting:
                if s.column not in known_col_names and s.column not in unknown_columns:
                    unknown_columns.append(s.column)
                    warnings.append(
                        f"Sort column '{s.column}' not in known columns for {sa.display_name}"
                    )

        # --- Filter consistency ---
        for f in analysis.filters:
            if f.operator == FilterOperator.BETWEEN and len(f.values) != 2:
                warnings.append(
                    f"BETWEEN filter on '{f.column}' requires exactly 2 values, got {len(f.values)}"
                )
            if f.operator in (FilterOperator.IS_NULL, FilterOperator.IS_NOT_NULL) and f.values:
                warnings.append(
                    f"IS NULL/IS NOT NULL filter on '{f.column}' should have no values"
                )

        return ValidationResult(
            valid=len(warnings) == 0,
            warnings=warnings,
            unknown_columns=unknown_columns,
            unknown_subject_area=unknown_subject_area,
        )
