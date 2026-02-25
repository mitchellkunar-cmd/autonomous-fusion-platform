"""Tests for the FBDI validator."""

from __future__ import annotations

import pytest

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.schemas import CellValue, FbdiFileDefinition, RowData, SheetData
from fbdi_agent.validator import FbdiValidator


@pytest.fixture
def fbdi_kb() -> FbdiKnowledgeBase:
    return FbdiKnowledgeBase()


@pytest.fixture
def validator(fbdi_kb: FbdiKnowledgeBase) -> FbdiValidator:
    return FbdiValidator(fbdi_kb)


def _make_inv_file_def(**overrides) -> FbdiFileDefinition:
    defaults = {
        "template_id": "InvTransactionsInterface",
        "template_display_name": "Inventory Transactions Import",
        "sheets": [
            SheetData(
                sheet_name="InvTransactionsInterface",
                headers=["TransactionType", "TransactionDate", "ItemNumber",
                         "TransactionQuantity", "TransactionUOM", "OrganizationCode", "Subinventory"],
                rows=[
                    RowData(cells=[
                        CellValue(column="TransactionType", value="Miscellaneous Receipt"),
                        CellValue(column="TransactionDate", value="2026/02/24"),
                        CellValue(column="ItemNumber", value="AS54888"),
                        CellValue(column="TransactionQuantity", value="500"),
                        CellValue(column="TransactionUOM", value="Ea"),
                        CellValue(column="OrganizationCode", value="AUS"),
                        CellValue(column="Subinventory", value="Raw"),
                    ]),
                ],
            ),
        ],
        "description": "Test inventory transaction",
        "warnings": [],
    }
    defaults.update(overrides)
    return FbdiFileDefinition(**defaults)


class TestFbdiValidator:

    def test_valid_file_passes(self, validator: FbdiValidator) -> None:
        result = validator.validate(_make_inv_file_def())
        assert result.valid
        assert result.errors == []
        assert result.warnings == []

    def test_unknown_template_fails(self, validator: FbdiValidator) -> None:
        file_def = _make_inv_file_def(template_id="FakeTemplate")
        result = validator.validate(file_def)
        assert not result.valid
        assert any("not found" in e for e in result.errors)

    def test_unknown_sheet_fails(self, validator: FbdiValidator) -> None:
        file_def = _make_inv_file_def(sheets=[
            SheetData(
                sheet_name="FakeSheet",
                headers=["Col1"],
                rows=[RowData(cells=[CellValue(column="Col1", value="x")])],
            ),
        ])
        result = validator.validate(file_def)
        assert not result.valid
        assert any("FakeSheet" in e for e in result.errors)

    def test_unknown_column_warns(self, validator: FbdiValidator) -> None:
        file_def = _make_inv_file_def(sheets=[
            SheetData(
                sheet_name="InvTransactionsInterface",
                headers=["TransactionType", "TransactionDate", "ItemNumber",
                         "TransactionQuantity", "TransactionUOM", "OrganizationCode",
                         "Subinventory", "FakeColumn"],
                rows=[
                    RowData(cells=[
                        CellValue(column="TransactionType", value="Miscellaneous Receipt"),
                        CellValue(column="TransactionDate", value="2026/02/24"),
                        CellValue(column="ItemNumber", value="X"),
                        CellValue(column="TransactionQuantity", value="1"),
                        CellValue(column="TransactionUOM", value="Ea"),
                        CellValue(column="OrganizationCode", value="ORG"),
                        CellValue(column="Subinventory", value="SUB"),
                        CellValue(column="FakeColumn", value="junk"),
                    ]),
                ],
            ),
        ])
        result = validator.validate(file_def)
        assert "FakeColumn" in result.unknown_columns.get("InvTransactionsInterface", [])

    def test_missing_required_column_fails(self, validator: FbdiValidator) -> None:
        file_def = _make_inv_file_def(sheets=[
            SheetData(
                sheet_name="InvTransactionsInterface",
                headers=["TransactionType", "ItemNumber"],
                rows=[
                    RowData(cells=[
                        CellValue(column="TransactionType", value="Miscellaneous Receipt"),
                        CellValue(column="ItemNumber", value="X"),
                        # Missing: TransactionDate, TransactionQuantity, TransactionUOM,
                        #          OrganizationCode, Subinventory
                    ]),
                ],
            ),
        ])
        result = validator.validate(file_def)
        assert not result.valid
        missing = result.missing_required.get("InvTransactionsInterface", [])
        assert "TransactionDate" in missing
        assert "TransactionQuantity" in missing

    def test_invalid_date_format(self, validator: FbdiValidator) -> None:
        file_def = _make_inv_file_def(sheets=[
            SheetData(
                sheet_name="InvTransactionsInterface",
                headers=["TransactionType", "TransactionDate", "ItemNumber",
                         "TransactionQuantity", "TransactionUOM", "OrganizationCode", "Subinventory"],
                rows=[
                    RowData(cells=[
                        CellValue(column="TransactionType", value="Miscellaneous Receipt"),
                        CellValue(column="TransactionDate", value="02-24-2026"),  # wrong format
                        CellValue(column="ItemNumber", value="X"),
                        CellValue(column="TransactionQuantity", value="1"),
                        CellValue(column="TransactionUOM", value="Ea"),
                        CellValue(column="OrganizationCode", value="ORG"),
                        CellValue(column="Subinventory", value="SUB"),
                    ]),
                ],
            ),
        ])
        result = validator.validate(file_def)
        assert not result.valid
        assert any("YYYY/MM/DD" in m for m in result.type_mismatches)

    def test_invalid_number_format(self, validator: FbdiValidator) -> None:
        file_def = _make_inv_file_def(sheets=[
            SheetData(
                sheet_name="InvTransactionsInterface",
                headers=["TransactionType", "TransactionDate", "ItemNumber",
                         "TransactionQuantity", "TransactionUOM", "OrganizationCode", "Subinventory"],
                rows=[
                    RowData(cells=[
                        CellValue(column="TransactionType", value="Miscellaneous Receipt"),
                        CellValue(column="TransactionDate", value="2026/02/24"),
                        CellValue(column="ItemNumber", value="X"),
                        CellValue(column="TransactionQuantity", value="not-a-number"),
                        CellValue(column="TransactionUOM", value="Ea"),
                        CellValue(column="OrganizationCode", value="ORG"),
                        CellValue(column="Subinventory", value="SUB"),
                    ]),
                ],
            ),
        ])
        result = validator.validate(file_def)
        assert not result.valid
        assert any("not a valid number" in m for m in result.type_mismatches)

    def test_varchar_max_length_exceeded(self, validator: FbdiValidator) -> None:
        file_def = _make_inv_file_def(sheets=[
            SheetData(
                sheet_name="InvTransactionsInterface",
                headers=["TransactionType", "TransactionDate", "ItemNumber",
                         "TransactionQuantity", "TransactionUOM", "OrganizationCode", "Subinventory"],
                rows=[
                    RowData(cells=[
                        CellValue(column="TransactionType", value="Miscellaneous Receipt"),
                        CellValue(column="TransactionDate", value="2026/02/24"),
                        CellValue(column="ItemNumber", value="X"),
                        CellValue(column="TransactionQuantity", value="1"),
                        CellValue(column="TransactionUOM", value="Ea"),
                        CellValue(column="OrganizationCode", value="ORG"),
                        CellValue(column="Subinventory", value="A" * 50),  # max is 10
                    ]),
                ],
            ),
        ])
        result = validator.validate(file_def)
        assert any("exceeds max" in m for m in result.type_mismatches)

    def test_valid_gl_journal(self, validator: FbdiValidator) -> None:
        file_def = FbdiFileDefinition(
            template_id="GlInterface",
            template_display_name="GL Journal Import",
            sheets=[
                SheetData(
                    sheet_name="GlInterface",
                    headers=["LedgerName", "AccountingDate", "JournalSourceName",
                             "JournalCategoryName", "CurrencyCode", "JournalEntryName",
                             "Segment1", "Segment2", "Segment3", "EnteredDrAmount"],
                    rows=[
                        RowData(cells=[
                            CellValue(column="LedgerName", value="US Ledger"),
                            CellValue(column="AccountingDate", value="2026/02/24"),
                            CellValue(column="JournalSourceName", value="Spreadsheet"),
                            CellValue(column="JournalCategoryName", value="Adjustment"),
                            CellValue(column="CurrencyCode", value="USD"),
                            CellValue(column="JournalEntryName", value="ADJ-001"),
                            CellValue(column="Segment1", value="100"),
                            CellValue(column="Segment2", value="200"),
                            CellValue(column="Segment3", value="5010"),
                            CellValue(column="EnteredDrAmount", value="10000"),
                        ]),
                    ],
                ),
            ],
            description="GL journal test",
        )
        result = validator.validate(file_def)
        assert result.valid
