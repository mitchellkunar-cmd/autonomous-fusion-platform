"""Tests for the FBDI file generator."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.file_generator import FileGenerator
from fbdi_agent.schemas import ResolverResult
from otbi_agent.gateway_client import GatewayClient
from tests.conftest import make_gateway_response


@pytest.fixture
def fbdi_kb() -> FbdiKnowledgeBase:
    return FbdiKnowledgeBase()


@pytest.fixture
def mock_client() -> MagicMock:
    client = MagicMock(spec=GatewayClient)
    client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
    return client


def _make_resolved(**overrides) -> ResolverResult:
    defaults = {
        "module": "scm",
        "template_id": "InvTransactionsInterface",
        "template_display_name": "Inventory Transactions Import",
        "relevant_sheets": ["InvTransactionsInterface"],
        "reasoning": "test",
        "confidence": 0.95,
    }
    defaults.update(overrides)
    return ResolverResult(**defaults)


class TestFileGenerator:

    def test_generate_inventory_transaction(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        gen_json = json.dumps({
            "template_id": "InvTransactionsInterface",
            "template_display_name": "Inventory Transactions Import",
            "sheets": [{
                "sheet_name": "InvTransactionsInterface",
                "headers": ["TransactionType", "TransactionDate", "ItemNumber", "TransactionQuantity",
                            "TransactionUOM", "OrganizationCode", "Subinventory", "TransferOrganizationCode",
                            "TransferSubinventory", "LotNumber"],
                "rows": [{
                    "cells": [
                        {"column": "TransactionType", "value": "Direct Organization Transfer"},
                        {"column": "TransactionDate", "value": "2026/02/24"},
                        {"column": "ItemNumber", "value": "AS54888"},
                        {"column": "TransactionQuantity", "value": "500"},
                        {"column": "TransactionUOM", "value": "Ea"},
                        {"column": "OrganizationCode", "value": "AUS"},
                        {"column": "Subinventory", "value": "Raw"},
                        {"column": "TransferOrganizationCode", "value": "DAL"},
                        {"column": "TransferSubinventory", "value": "FG"},
                        {"column": "LotNumber", "value": "LOT-2026-001"},
                    ]
                }],
                "control_columns": {"IMPORT_STATUS": "NEW", "INTERFACE_ROW_ID": "1"},
            }],
            "description": "Transfer 500 units of AS54888 from Austin Raw to Dallas FG",
            "warnings": [],
        })
        mock_client.send_message.return_value = make_gateway_response(gen_json)

        generator = FileGenerator(mock_client, fbdi_kb)
        resolved = _make_resolved()
        result = generator.generate("Transfer 500 units of AS54888 from Austin to Dallas", resolved)

        assert result.template_id == "InvTransactionsInterface"
        assert len(result.sheets) == 1
        assert len(result.sheets[0].rows) == 1
        cells = {c.column: c.value for c in result.sheets[0].rows[0].cells}
        assert cells["ItemNumber"] == "AS54888"
        assert cells["TransactionQuantity"] == "500"

    def test_generate_multi_sheet(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        gen_json = json.dumps({
            "template_id": "ApInvoicesInterface",
            "template_display_name": "AP Invoices Import",
            "sheets": [
                {
                    "sheet_name": "ApInvoicesInterface",
                    "headers": ["InvoiceNumber", "InvoiceAmount", "InvoiceDate", "InvoiceCurrency",
                                "InvoiceType", "VendorName", "BusinessUnit", "Source"],
                    "rows": [{
                        "cells": [
                            {"column": "InvoiceNumber", "value": "INV-001"},
                            {"column": "InvoiceAmount", "value": "50000"},
                            {"column": "InvoiceDate", "value": "2026/02/24"},
                            {"column": "InvoiceCurrency", "value": "USD"},
                            {"column": "InvoiceType", "value": "Standard"},
                            {"column": "VendorName", "value": "Acme Corp"},
                            {"column": "BusinessUnit", "value": "US Operations"},
                            {"column": "Source", "value": "Manual"},
                        ]
                    }],
                    "control_columns": {"IMPORT_STATUS": "NEW"},
                },
                {
                    "sheet_name": "ApInvoiceLinesInterface",
                    "headers": ["InvoiceNumber", "LineNumber", "LineType", "Amount", "Description"],
                    "rows": [{
                        "cells": [
                            {"column": "InvoiceNumber", "value": "INV-001"},
                            {"column": "LineNumber", "value": "1"},
                            {"column": "LineType", "value": "Item"},
                            {"column": "Amount", "value": "50000"},
                            {"column": "Description", "value": "Consulting services"},
                        ]
                    }],
                    "control_columns": {"IMPORT_STATUS": "NEW"},
                },
            ],
            "description": "AP invoice for Acme Corp $50K",
            "warnings": [],
        })
        mock_client.send_message.return_value = make_gateway_response(gen_json)

        generator = FileGenerator(mock_client, fbdi_kb)
        resolved = _make_resolved(
            module="financials",
            template_id="ApInvoicesInterface",
            template_display_name="AP Invoices Import",
            relevant_sheets=["ApInvoicesInterface", "ApInvoiceLinesInterface"],
        )
        result = generator.generate("Import AP invoice for Acme Corp totaling $50,000", resolved)

        assert len(result.sheets) == 2
        assert result.sheets[0].sheet_name == "ApInvoicesInterface"
        assert result.sheets[1].sheet_name == "ApInvoiceLinesInterface"

    def test_generate_strips_markdown_fences(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        gen_json = "```json\n" + json.dumps({
            "template_id": "GlInterface",
            "template_display_name": "GL Journal Import",
            "sheets": [{
                "sheet_name": "GlInterface",
                "headers": ["LedgerName", "AccountingDate", "JournalSourceName",
                            "JournalCategoryName", "CurrencyCode", "JournalEntryName",
                            "Segment1", "Segment2", "Segment3", "EnteredDrAmount"],
                "rows": [{
                    "cells": [
                        {"column": "LedgerName", "value": "US Ledger"},
                        {"column": "AccountingDate", "value": "2026/02/24"},
                        {"column": "JournalSourceName", "value": "Spreadsheet"},
                        {"column": "JournalCategoryName", "value": "Adjustment"},
                        {"column": "CurrencyCode", "value": "USD"},
                        {"column": "JournalEntryName", "value": "ADJ-FEB-2026"},
                        {"column": "Segment1", "value": "100"},
                        {"column": "Segment2", "value": "200"},
                        {"column": "Segment3", "value": "5010"},
                        {"column": "EnteredDrAmount", "value": "10000"},
                    ]
                }],
                "control_columns": {"STATUS": "NEW"},
            }],
            "description": "GL journal adjustment",
            "warnings": [],
        }) + "\n```"
        mock_client.send_message.return_value = make_gateway_response(gen_json)

        generator = FileGenerator(mock_client, fbdi_kb)
        resolved = _make_resolved(
            module="financials",
            template_id="GlInterface",
            template_display_name="GL Journal Import",
            relevant_sheets=["GlInterface"],
        )
        result = generator.generate("Create a GL journal", resolved)
        assert result.template_id == "GlInterface"

    def test_generate_invalid_json_raises(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        mock_client.send_message.return_value = make_gateway_response("not json")

        generator = FileGenerator(mock_client, fbdi_kb)
        with pytest.raises(json.JSONDecodeError):
            generator.generate("query", _make_resolved())

    def test_system_prompt_contains_template_detail(
        self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase
    ) -> None:
        gen_json = json.dumps({
            "template_id": "InvTransactionsInterface",
            "template_display_name": "Inventory Transactions Import",
            "sheets": [{
                "sheet_name": "InvTransactionsInterface",
                "headers": ["ItemNumber"],
                "rows": [{"cells": [{"column": "ItemNumber", "value": "X"}]}],
                "control_columns": {},
            }],
            "description": "test",
            "warnings": [],
        })
        mock_client.send_message.return_value = make_gateway_response(gen_json)

        generator = FileGenerator(mock_client, fbdi_kb)
        generator.generate("query", _make_resolved())

        call_args = mock_client.send_message.call_args
        system_prompt = call_args.kwargs.get("system", call_args.args[0] if call_args.args else "")
        assert "ItemNumber" in system_prompt
        assert "TransactionQuantity" in system_prompt
        assert "REQUIRED" in system_prompt
