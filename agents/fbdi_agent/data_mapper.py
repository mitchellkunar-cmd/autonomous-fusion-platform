"""Map external data (CSV, JSON, flat dicts) into FBDI SheetData format."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.schemas import CellValue, FbdiFileDefinition, RowData, SheetData


class DataMapper:
    """Maps external data sources into FBDI-formatted SheetData."""

    def __init__(self, kb: FbdiKnowledgeBase) -> None:
        self._kb = kb

    def from_csv(
        self,
        template_id: str,
        sheet_name: str,
        csv_content: str,
        column_mapping: dict[str, str] | None = None,
    ) -> SheetData:
        """Parse CSV content and map columns to FBDI template columns.

        Args:
            template_id: The FBDI template ID.
            sheet_name: The target sheet name within the template.
            csv_content: Raw CSV text content.
            column_mapping: Optional mapping of {source_header: fbdi_column_name}.
                           If None, headers are matched by exact name.
        """
        sheet = self._kb.find_sheet(template_id, sheet_name)
        if sheet is None:
            raise ValueError(f"Sheet {sheet_name} not found in template {template_id}")

        valid_columns = {col.name for col in sheet.columns}
        reader = csv.DictReader(io.StringIO(csv_content))

        rows: list[RowData] = []
        mapped_headers: set[str] = set()

        for src_row in reader:
            cells: list[CellValue] = []
            for src_col, value in src_row.items():
                fbdi_col = (column_mapping or {}).get(src_col, src_col)
                if fbdi_col in valid_columns and value:
                    cells.append(CellValue(column=fbdi_col, value=str(value).strip()))
                    mapped_headers.add(fbdi_col)
            if cells:
                rows.append(RowData(cells=cells))

        return SheetData(
            sheet_name=sheet_name,
            headers=sorted(mapped_headers),
            rows=rows,
        )

    def from_json_records(
        self,
        template_id: str,
        sheet_name: str,
        records: list[dict[str, str]],
        column_mapping: dict[str, str] | None = None,
    ) -> SheetData:
        """Map a list of JSON records to FBDI format.

        Args:
            template_id: The FBDI template ID.
            sheet_name: The target sheet name.
            records: List of dicts with key-value pairs.
            column_mapping: Optional mapping of {source_key: fbdi_column_name}.
        """
        sheet = self._kb.find_sheet(template_id, sheet_name)
        if sheet is None:
            raise ValueError(f"Sheet {sheet_name} not found in template {template_id}")

        valid_columns = {col.name for col in sheet.columns}
        rows: list[RowData] = []
        mapped_headers: set[str] = set()

        for record in records:
            cells: list[CellValue] = []
            for src_key, value in record.items():
                fbdi_col = (column_mapping or {}).get(src_key, src_key)
                if fbdi_col in valid_columns and value:
                    cells.append(CellValue(column=fbdi_col, value=str(value).strip()))
                    mapped_headers.add(fbdi_col)
            if cells:
                rows.append(RowData(cells=cells))

        return SheetData(
            sheet_name=sheet_name,
            headers=sorted(mapped_headers),
            rows=rows,
        )

    def apply_defaults(
        self,
        template_id: str,
        sheet_data: SheetData,
    ) -> SheetData:
        """Apply template common defaults to rows missing those columns."""
        tmpl = self._kb.find_template(template_id)
        if tmpl is None:
            return sheet_data

        defaults = tmpl.common_defaults
        if not defaults:
            return sheet_data

        # Find which default columns are valid for this sheet
        sheet = self._kb.find_sheet(template_id, sheet_data.sheet_name)
        if sheet is None:
            return sheet_data
        valid_columns = {col.name for col in sheet.columns}
        applicable_defaults = {k: v for k, v in defaults.items() if k in valid_columns}

        if not applicable_defaults:
            return sheet_data

        new_rows: list[RowData] = []
        new_headers = set(sheet_data.headers)

        for row in sheet_data.rows:
            existing_cols = {cell.column for cell in row.cells}
            new_cells = list(row.cells)
            for col_name, default_val in applicable_defaults.items():
                if col_name not in existing_cols:
                    new_cells.append(CellValue(column=col_name, value=default_val))
                    new_headers.add(col_name)
            new_rows.append(RowData(cells=new_cells))

        return SheetData(
            sheet_name=sheet_data.sheet_name,
            headers=sorted(new_headers),
            rows=new_rows,
            control_columns=sheet_data.control_columns,
        )
