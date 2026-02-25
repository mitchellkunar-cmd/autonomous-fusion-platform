"""Tests for the FBDI multi-sheet handler."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.multi_sheet_handler import MultiSheetHandler
from fbdi_agent.schemas import CellValue, FbdiFileDefinition, RowData, SheetData


@pytest.fixture
def fbdi_kb() -> FbdiKnowledgeBase:
    return FbdiKnowledgeBase()


@pytest.fixture
def handler(fbdi_kb: FbdiKnowledgeBase) -> MultiSheetHandler:
    return MultiSheetHandler(fbdi_kb)


def _make_file_def(**overrides) -> FbdiFileDefinition:
    defaults = {
        "template_id": "ApInvoicesInterface",
        "template_display_name": "AP Invoices Import",
        "sheets": [
            SheetData(
                sheet_name="ApInvoicesInterface",
                headers=["InvoiceNumber", "InvoiceAmount", "InvoiceDate", "InvoiceCurrency",
                         "InvoiceType", "VendorName", "BusinessUnit", "Source"],
                rows=[
                    RowData(cells=[
                        CellValue(column="InvoiceNumber", value="INV-001"),
                        CellValue(column="InvoiceAmount", value="50000"),
                        CellValue(column="InvoiceDate", value="2026/02/24"),
                        CellValue(column="InvoiceCurrency", value="USD"),
                        CellValue(column="InvoiceType", value="Standard"),
                        CellValue(column="VendorName", value="Acme Corp"),
                        CellValue(column="BusinessUnit", value="US Operations"),
                        CellValue(column="Source", value="Manual"),
                    ]),
                ],
                control_columns={"IMPORT_STATUS": "NEW"},
            ),
            SheetData(
                sheet_name="ApInvoiceLinesInterface",
                headers=["InvoiceNumber", "LineNumber", "LineType", "Amount"],
                rows=[
                    RowData(cells=[
                        CellValue(column="InvoiceNumber", value="INV-001"),
                        CellValue(column="LineNumber", value="1"),
                        CellValue(column="LineType", value="Item"),
                        CellValue(column="Amount", value="50000"),
                    ]),
                ],
                control_columns={"IMPORT_STATUS": "NEW"},
            ),
        ],
        "description": "Test AP invoice",
        "warnings": [],
    }
    defaults.update(overrides)
    return FbdiFileDefinition(**defaults)


class TestMultiSheetHandler:

    def test_generate_csv_single_sheet(self, handler: MultiSheetHandler) -> None:
        file_def = _make_file_def(sheets=[
            SheetData(
                sheet_name="ApInvoicesInterface",
                headers=["InvoiceNumber", "InvoiceAmount"],
                rows=[
                    RowData(cells=[
                        CellValue(column="InvoiceNumber", value="INV-001"),
                        CellValue(column="InvoiceAmount", value="50000"),
                    ]),
                ],
                control_columns={"IMPORT_STATUS": "NEW"},
            ),
        ])
        csvs = handler.generate_csv(file_def)
        assert "ApInvoicesInterface" in csvs

        reader = csv.reader(io.StringIO(csvs["ApInvoicesInterface"]))
        headers = next(reader)
        assert "IMPORT_STATUS" in headers  # Control column present
        assert "IMPORT_SET" in headers  # From KB control columns
        data_row = next(reader)
        assert "NEW" in data_row  # Control column value
        assert "INV-001" in data_row

    def test_generate_csv_multi_sheet(self, handler: MultiSheetHandler) -> None:
        file_def = _make_file_def()
        csvs = handler.generate_csv(file_def)

        assert len(csvs) == 2
        assert "ApInvoicesInterface" in csvs
        assert "ApInvoiceLinesInterface" in csvs

    def test_write_files(self, handler: MultiSheetHandler, tmp_path: Path) -> None:
        file_def = _make_file_def()
        written = handler.write_files(file_def, tmp_path / "output")

        assert len(written) == 2
        for p in written:
            assert p.exists()
            content = p.read_text()
            assert len(content) > 0

    def test_validate_cross_references_clean(self, handler: MultiSheetHandler) -> None:
        file_def = _make_file_def()
        warnings = handler.validate_cross_references(file_def)
        assert len(warnings) == 0  # INV-001 exists in both sheets

    def test_validate_cross_references_orphan(self, handler: MultiSheetHandler) -> None:
        file_def = _make_file_def(sheets=[
            SheetData(
                sheet_name="ApInvoicesInterface",
                headers=["InvoiceNumber"],
                rows=[
                    RowData(cells=[CellValue(column="InvoiceNumber", value="INV-001")]),
                ],
            ),
            SheetData(
                sheet_name="ApInvoiceLinesInterface",
                headers=["InvoiceNumber", "LineNumber"],
                rows=[
                    RowData(cells=[
                        CellValue(column="InvoiceNumber", value="INV-999"),  # orphan
                        CellValue(column="LineNumber", value="1"),
                    ]),
                ],
            ),
        ])
        warnings = handler.validate_cross_references(file_def)
        assert len(warnings) > 0
        assert "INV-999" in warnings[0]

    def test_single_sheet_no_cross_ref_warnings(self, handler: MultiSheetHandler) -> None:
        file_def = _make_file_def(sheets=[
            SheetData(
                sheet_name="GlInterface",
                headers=["LedgerName"],
                rows=[RowData(cells=[CellValue(column="LedgerName", value="US Ledger")])],
            ),
        ])
        file_def.template_id = "GlInterface"
        warnings = handler.validate_cross_references(file_def)
        assert len(warnings) == 0

    def test_csv_column_order_control_first(self, handler: MultiSheetHandler) -> None:
        """Control columns should appear before data columns in CSV output."""
        file_def = _make_file_def(sheets=[
            SheetData(
                sheet_name="ApInvoicesInterface",
                headers=["InvoiceNumber"],
                rows=[RowData(cells=[CellValue(column="InvoiceNumber", value="X")])],
                control_columns={"IMPORT_STATUS": "NEW"},
            ),
        ])
        csvs = handler.generate_csv(file_def)
        reader = csv.reader(io.StringIO(csvs["ApInvoicesInterface"]))
        headers = next(reader)
        # Control columns from KB should come first
        import_status_idx = headers.index("IMPORT_STATUS")
        invoice_idx = headers.index("InvoiceNumber")
        assert import_status_idx < invoice_idx
