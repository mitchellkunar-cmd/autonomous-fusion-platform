"""Tests for the FBDI data mapper."""

from __future__ import annotations

import pytest

from fbdi_agent.data_mapper import DataMapper
from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase


@pytest.fixture
def fbdi_kb() -> FbdiKnowledgeBase:
    return FbdiKnowledgeBase()


@pytest.fixture
def mapper(fbdi_kb: FbdiKnowledgeBase) -> DataMapper:
    return DataMapper(fbdi_kb)


class TestDataMapper:

    def test_from_csv_basic(self, mapper: DataMapper) -> None:
        csv_content = (
            "ItemNumber,TransactionQuantity,TransactionUOM,OrganizationCode,Subinventory,TransactionType,TransactionDate\n"
            "ITEM-001,100,Ea,AUS,Raw,Miscellaneous Receipt,2026/02/24\n"
            "ITEM-002,200,Ea,AUS,FG,Miscellaneous Receipt,2026/02/24\n"
        )
        sheet = mapper.from_csv("InvTransactionsInterface", "InvTransactionsInterface", csv_content)

        assert sheet.sheet_name == "InvTransactionsInterface"
        assert len(sheet.rows) == 2
        assert "ItemNumber" in sheet.headers
        assert "TransactionQuantity" in sheet.headers

        # Check first row values
        cells = {c.column: c.value for c in sheet.rows[0].cells}
        assert cells["ItemNumber"] == "ITEM-001"
        assert cells["TransactionQuantity"] == "100"

    def test_from_csv_with_column_mapping(self, mapper: DataMapper) -> None:
        csv_content = (
            "item,qty,uom,org\n"
            "ITEM-001,100,Ea,AUS\n"
        )
        mapping = {
            "item": "ItemNumber",
            "qty": "TransactionQuantity",
            "uom": "TransactionUOM",
            "org": "OrganizationCode",
        }
        sheet = mapper.from_csv(
            "InvTransactionsInterface", "InvTransactionsInterface",
            csv_content, column_mapping=mapping,
        )

        assert len(sheet.rows) == 1
        cells = {c.column: c.value for c in sheet.rows[0].cells}
        assert cells["ItemNumber"] == "ITEM-001"
        assert cells["TransactionQuantity"] == "100"

    def test_from_csv_ignores_unknown_columns(self, mapper: DataMapper) -> None:
        csv_content = (
            "ItemNumber,UnknownCol,TransactionQuantity\n"
            "ITEM-001,junk,100\n"
        )
        sheet = mapper.from_csv("InvTransactionsInterface", "InvTransactionsInterface", csv_content)
        assert "UnknownCol" not in sheet.headers

    def test_from_csv_invalid_sheet_raises(self, mapper: DataMapper) -> None:
        with pytest.raises(ValueError, match="not found"):
            mapper.from_csv("InvTransactionsInterface", "FakeSheet", "a,b\n1,2\n")

    def test_from_json_records(self, mapper: DataMapper) -> None:
        records = [
            {"ItemNumber": "AS54888", "TransactionQuantity": "500", "TransactionUOM": "Ea"},
            {"ItemNumber": "BX12345", "TransactionQuantity": "100", "TransactionUOM": "Ea"},
        ]
        sheet = mapper.from_json_records(
            "InvTransactionsInterface", "InvTransactionsInterface", records,
        )
        assert len(sheet.rows) == 2
        cells = {c.column: c.value for c in sheet.rows[0].cells}
        assert cells["ItemNumber"] == "AS54888"

    def test_from_json_records_with_mapping(self, mapper: DataMapper) -> None:
        records = [{"item_num": "X", "qty": "10"}]
        mapping = {"item_num": "ItemNumber", "qty": "TransactionQuantity"}
        sheet = mapper.from_json_records(
            "InvTransactionsInterface", "InvTransactionsInterface",
            records, column_mapping=mapping,
        )
        cells = {c.column: c.value for c in sheet.rows[0].cells}
        assert cells["ItemNumber"] == "X"

    def test_apply_defaults(self, mapper: DataMapper, fbdi_kb: FbdiKnowledgeBase) -> None:
        records = [{"ItemNumber": "AS54888", "TransactionQuantity": "500"}]
        sheet = mapper.from_json_records(
            "InvTransactionsInterface", "InvTransactionsInterface", records,
        )
        # InvTransactionsInterface has default TransactionUOM=Ea
        sheet = mapper.apply_defaults("InvTransactionsInterface", sheet)

        cells = {c.column: c.value for c in sheet.rows[0].cells}
        assert cells.get("TransactionUOM") == "Ea"

    def test_apply_defaults_does_not_overwrite(self, mapper: DataMapper) -> None:
        records = [{"ItemNumber": "AS54888", "TransactionUOM": "Kg"}]
        sheet = mapper.from_json_records(
            "InvTransactionsInterface", "InvTransactionsInterface", records,
        )
        sheet = mapper.apply_defaults("InvTransactionsInterface", sheet)

        cells = {c.column: c.value for c in sheet.rows[0].cells}
        assert cells["TransactionUOM"] == "Kg"  # Not overwritten
