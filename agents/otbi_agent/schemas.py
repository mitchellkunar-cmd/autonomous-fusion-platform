"""Pydantic models shared across all OTBI agent components."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Knowledge base types
# ---------------------------------------------------------------------------


class DataType(str, Enum):
    VARCHAR = "VARCHAR"
    NUMBER = "NUMBER"
    DATE = "DATE"
    TIMESTAMP = "TIMESTAMP"


class ColumnDef(BaseModel):
    name: str
    display_name: str
    data_type: DataType
    description: str
    folder: str = ""


class CommonFilter(BaseModel):
    column: str
    operator: str
    typical_values: list[str] = []


class SubjectArea(BaseModel):
    id: str  # e.g. oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM
    display_name: str
    description: str
    columns: list[ColumnDef]
    common_filters: list[CommonFilter] = []
    related_subject_areas: list[str] = []


class ModuleIndex(BaseModel):
    file: str
    display_name: str
    keywords: list[str]


class KnowledgeBaseIndex(BaseModel):
    version: str
    modules: dict[str, ModuleIndex]


class ModuleData(BaseModel):
    module: str
    display_name: str
    subject_areas: list[SubjectArea]


# ---------------------------------------------------------------------------
# Analysis definition (output)
# ---------------------------------------------------------------------------


class FilterOperator(str, Enum):
    EQ = "="
    NEQ = "<>"
    GT = ">"
    GTE = ">="
    LT = "<"
    LTE = "<="
    BETWEEN = "BETWEEN"
    IN = "IN"
    LIKE = "LIKE"
    IS_NULL = "IS NULL"
    IS_NOT_NULL = "IS NOT NULL"


class SortDirection(str, Enum):
    ASC = "ASC"
    DESC = "DESC"


class AnalysisColumn(BaseModel):
    name: str
    display_name: str
    formula: str | None = None
    aggregation: str | None = None  # SUM, COUNT, AVG, MIN, MAX, COUNT_DISTINCT


class AnalysisFilter(BaseModel):
    column: str
    operator: FilterOperator
    values: list[str]


class AnalysisSort(BaseModel):
    column: str
    direction: SortDirection = SortDirection.DESC


class AnalysisDefinition(BaseModel):
    """The final structured output representing an OTBI analysis."""

    subject_area: str
    subject_area_display_name: str
    columns: list[AnalysisColumn]
    filters: list[AnalysisFilter]
    sorting: list[AnalysisSort] = []
    grouping: list[str] = []
    description: str
    warnings: list[str] = []


# ---------------------------------------------------------------------------
# Resolver / validation intermediaries
# ---------------------------------------------------------------------------


class ResolverResult(BaseModel):
    module: str
    subject_area_id: str
    subject_area_display_name: str
    relevant_columns: list[str]
    reasoning: str
    confidence: float = Field(ge=0.0, le=1.0)


class ValidationResult(BaseModel):
    valid: bool
    warnings: list[str]
    unknown_columns: list[str]
    unknown_subject_area: bool
