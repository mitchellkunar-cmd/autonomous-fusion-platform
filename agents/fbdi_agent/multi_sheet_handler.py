"""Handle multi-sheet FBDI templates with cross-references between sheets."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.schemas import FbdiFileDefinition, SheetData


class MultiSheetHandler:
    """Generates multi-sheet CSV output and validates cross-sheet references."""

    def __init__(self, kb: FbdiKnowledgeBase) -> None:
        self._kb = kb

    def generate_csv(self, file_def: FbdiFileDefinition) -> dict[str, str]:
        """Generate CSV content for each sheet in the FBDI file definition.

        Returns a dict mapping sheet_name -> CSV string content.
        """
        result: dict[str, str] = {}
        for sheet in file_def.sheets:
            result[sheet.sheet_name] = self._sheet_to_csv(sheet, file_def.template_id)
        return result

    def _sheet_to_csv(self, sheet: SheetData, template_id: str) -> str:
        """Convert a SheetData to CSV format with proper FBDI structure."""
        tmpl_sheet = self._kb.find_sheet(template_id, sheet.sheet_name)

        # Build header order: control columns first, then data columns
        control_cols = tmpl_sheet.control_columns if tmpl_sheet else []
        data_headers = sheet.headers
        all_headers = list(control_cols) + [h for h in data_headers if h not in control_cols]

        output = io.StringIO()
        writer = csv.writer(output)

        # Write header row
        writer.writerow(all_headers)

        # Write data rows
        for row in sheet.rows:
            cell_map = {cell.column: cell.value for cell in row.cells}
            csv_row: list[str] = []
            for header in all_headers:
                if header in sheet.control_columns:
                    csv_row.append(sheet.control_columns[header])
                elif header in control_cols:
                    csv_row.append("")
                else:
                    csv_row.append(cell_map.get(header, ""))
            writer.writerow(csv_row)

        return output.getvalue()

    def write_files(self, file_def: FbdiFileDefinition, output_dir: Path) -> list[Path]:
        """Write CSV files to the output directory.

        Returns list of written file paths.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        csvs = self.generate_csv(file_def)
        written: list[Path] = []
        for sheet_name, content in csvs.items():
            file_path = output_dir / f"{sheet_name}.csv"
            file_path.write_text(content, encoding="utf-8")
            written.append(file_path)
        return written

    def validate_cross_references(self, file_def: FbdiFileDefinition) -> list[str]:
        """Check cross-sheet reference integrity (e.g., line sheet references valid headers).

        Returns list of warning messages.
        """
        warnings: list[str] = []
        tmpl = self._kb.find_template(file_def.template_id)
        if tmpl is None or len(file_def.sheets) < 2:
            return warnings

        # Build sets of linking column values per sheet
        sheet_values: dict[str, dict[str, set[str]]] = {}
        for sheet in file_def.sheets:
            col_values: dict[str, set[str]] = {}
            for row in sheet.rows:
                for cell in row.cells:
                    col_values.setdefault(cell.column, set()).add(cell.value)
            sheet_values[sheet.sheet_name] = col_values

        # Find common columns between sheets (linking keys)
        sheet_names = [s.sheet_name for s in file_def.sheets]
        if len(sheet_names) >= 2:
            header_sheet = file_def.sheets[0]
            for line_sheet in file_def.sheets[1:]:
                header_cols = sheet_values.get(header_sheet.sheet_name, {})
                line_cols = sheet_values.get(line_sheet.sheet_name, {})

                # Find common column names (linking keys)
                common = set(header_cols.keys()) & set(line_cols.keys())
                for col in common:
                    orphans = line_cols[col] - header_cols[col]
                    if orphans:
                        warnings.append(
                            f"Sheet '{line_sheet.sheet_name}' has {col} values "
                            f"{orphans} not found in '{header_sheet.sheet_name}'"
                        )

        return warnings
