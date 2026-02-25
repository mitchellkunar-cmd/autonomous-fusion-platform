"""Pydantic models shared across all FBDI agent components."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Knowledge base types
# ---------------------------------------------------------------------------


class FbdiDataType(str, Enum):
    VARCHAR = "VARCHAR"
    NUMBER = "NUMBER"
    DATE = "DATE"
    TIMESTAMP = "TIMESTAMP"


class FbdiColumnDef(BaseModel):
    name: str
    display_name: str
    data_type: FbdiDataType
    max_length: int | None = None
    required: bool = False
    description: str = ""


class FbdiSheet(BaseModel):
    sheet_name: str
    description: str
    columns: list[FbdiColumnDef]
    control_columns: list[str] = []


class FbdiTemplate(BaseModel):
    template_id: str
    display_name: str
    description: str
    interface_table: str
    sheets: list[FbdiSheet]
    related_templates: list[str] = []
    common_defaults: dict[str, str] = {}


class FbdiModuleIndex(BaseModel):
    file: str
    display_name: str
    keywords: list[str]


class FbdiKnowledgeBaseIndex(BaseModel):
    version: str
    modules: dict[str, FbdiModuleIndex]


class FbdiModuleData(BaseModel):
    module: str
    display_name: str
    templates: list[FbdiTemplate]


# ---------------------------------------------------------------------------
# Template resolver output
# ---------------------------------------------------------------------------


class ResolverResult(BaseModel):
    module: str
    template_id: str
    template_display_name: str
    relevant_sheets: list[str]
    reasoning: str
    confidence: float = Field(ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# Data mapping / file generation
# ---------------------------------------------------------------------------


class CellValue(BaseModel):
    """A single cell value with optional type coercion."""
    column: str
    value: str


class RowData(BaseModel):
    """A single row of FBDI data."""
    cells: list[CellValue]


class SheetData(BaseModel):
    """Data for one sheet within an FBDI file."""
    sheet_name: str
    headers: list[str]
    rows: list[RowData]
    control_columns: dict[str, str] = {}


class FbdiFileDefinition(BaseModel):
    """Complete FBDI file definition ready for CSV generation."""
    template_id: str
    template_display_name: str
    sheets: list[SheetData]
    description: str
    warnings: list[str] = []


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


class ValidationResult(BaseModel):
    valid: bool
    warnings: list[str]
    errors: list[str]
    missing_required: dict[str, list[str]] = {}  # sheet_name -> [column_names]
    unknown_columns: dict[str, list[str]] = {}  # sheet_name -> [column_names]
    type_mismatches: list[str] = []
