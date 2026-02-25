"""End-to-end tests for the FBDI agent with mocked gateway."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.file_generator import FileGenerator
from fbdi_agent.multi_sheet_handler import MultiSheetHandler
from fbdi_agent.template_resolver import TemplateResolver
from fbdi_agent.validator import FbdiValidator
from otbi_agent.gateway_client import GatewayClient
from tests.conftest import make_gateway_response


@pytest.fixture
def fbdi_kb() -> FbdiKnowledgeBase:
    return FbdiKnowledgeBase()


def _mock_client() -> MagicMock:
    client = MagicMock(spec=GatewayClient)
    client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
    return client


class TestFbdiEndToEnd:

    def test_full_pipeline_inventory_transfer(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        """Full pipeline: resolve → generate → validate for inventory transfer."""
        client = _mock_client()

        resolver_json = json.dumps({
            "module": "scm",
            "template_id": "InvTransactionsInterface",
            "template_display_name": "Inventory Transactions Import",
            "relevant_sheets": ["InvTransactionsInterface"],
            "reasoning": "User wants to transfer inventory between organizations",
            "confidence": 0.95,
        })

        gen_json = json.dumps({
            "template_id": "InvTransactionsInterface",
            "template_display_name": "Inventory Transactions Import",
            "sheets": [{
                "sheet_name": "InvTransactionsInterface",
                "headers": ["TransactionType", "TransactionDate", "ItemNumber",
                            "TransactionQuantity", "TransactionUOM", "OrganizationCode",
                            "Subinventory", "TransferOrganizationCode", "TransferSubinventory",
                            "LotNumber"],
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
                "control_columns": {"IMPORT_STATUS": "NEW"},
            }],
            "description": "Transfer 500 units of AS54888 from Austin Raw to Dallas FG",
            "warnings": [],
        })

        client.send_message.side_effect = [
            make_gateway_response(resolver_json),
            make_gateway_response(gen_json),
        ]

        # Run pipeline
        resolver = TemplateResolver(client, fbdi_kb)
        generator = FileGenerator(client, fbdi_kb)
        validator = FbdiValidator(fbdi_kb)

        resolved = resolver.resolve(
            "Create an inventory transfer file to move 500 units of AS54888 "
            "from Austin organization subinventory Raw to Dallas organization "
            "subinventory FG with lot number LOT-2026-001"
        )
        file_def = generator.generate(
            "Create an inventory transfer file to move 500 units of AS54888 "
            "from Austin organization subinventory Raw to Dallas organization "
            "subinventory FG with lot number LOT-2026-001",
            resolved,
        )
        validation = validator.validate(file_def)

        assert resolved.module == "scm"
        assert resolved.confidence > 0.9
        assert file_def.template_id == "InvTransactionsInterface"
        assert len(file_def.sheets) == 1
        assert len(file_def.sheets[0].rows) == 1
        assert validation.valid

    def test_full_pipeline_with_csv_output(self, fbdi_kb: FbdiKnowledgeBase, tmp_path: Path) -> None:
        """Full pipeline with CSV file writing."""
        client = _mock_client()

        resolver_json = json.dumps({
            "module": "financials",
            "template_id": "GlInterface",
            "template_display_name": "GL Journal Import",
            "relevant_sheets": ["GlInterface"],
            "reasoning": "GL journal entry",
            "confidence": 0.9,
        })

        gen_json = json.dumps({
            "template_id": "GlInterface",
            "template_display_name": "GL Journal Import",
            "sheets": [{
                "sheet_name": "GlInterface",
                "headers": ["LedgerName", "AccountingDate", "JournalSourceName",
                            "JournalCategoryName", "CurrencyCode", "JournalEntryName",
                            "Segment1", "Segment2", "Segment3", "EnteredDrAmount"],
                "rows": [
                    {"cells": [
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
                    ]},
                    {"cells": [
                        {"column": "LedgerName", "value": "US Ledger"},
                        {"column": "AccountingDate", "value": "2026/02/24"},
                        {"column": "JournalSourceName", "value": "Spreadsheet"},
                        {"column": "JournalCategoryName", "value": "Adjustment"},
                        {"column": "CurrencyCode", "value": "USD"},
                        {"column": "JournalEntryName", "value": "ADJ-FEB-2026"},
                        {"column": "Segment1", "value": "100"},
                        {"column": "Segment2", "value": "300"},
                        {"column": "Segment3", "value": "4010"},
                        {"column": "EnteredDrAmount", "value": "10000"},
                    ]},
                ],
                "control_columns": {"STATUS": "NEW"},
            }],
            "description": "GL journal with two lines",
            "warnings": [],
        })

        client.send_message.side_effect = [
            make_gateway_response(resolver_json),
            make_gateway_response(gen_json),
        ]

        resolver = TemplateResolver(client, fbdi_kb)
        generator = FileGenerator(client, fbdi_kb)
        validator = FbdiValidator(fbdi_kb)
        handler = MultiSheetHandler(fbdi_kb)

        resolved = resolver.resolve("Create a GL journal adjustment for $10K")
        file_def = generator.generate("Create a GL journal adjustment for $10K", resolved)
        validation = validator.validate(file_def)

        assert validation.valid

        # Write CSV files
        output_dir = tmp_path / "gl_output"
        written = handler.write_files(file_def, output_dir)
        assert len(written) == 1
        assert written[0].name == "GlInterface.csv"
        content = written[0].read_text()
        assert "US Ledger" in content
        assert "10000" in content

    def test_pipeline_with_unknown_columns(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        """Pipeline where LLM returns columns not in KB → validation warns."""
        client = _mock_client()

        resolver_json = json.dumps({
            "module": "hcm",
            "template_id": "HcmWorkerImport",
            "template_display_name": "Worker Import",
            "relevant_sheets": ["HcmWorkerImport"],
            "reasoning": "Worker import",
            "confidence": 0.85,
        })

        gen_json = json.dumps({
            "template_id": "HcmWorkerImport",
            "template_display_name": "Worker Import",
            "sheets": [{
                "sheet_name": "HcmWorkerImport",
                "headers": ["LastName", "FirstName", "EffectiveStartDate",
                            "PersonType", "LegalEmployer", "BusinessUnit",
                            "CustomAttribute1"],
                "rows": [{
                    "cells": [
                        {"column": "LastName", "value": "Smith"},
                        {"column": "FirstName", "value": "John"},
                        {"column": "EffectiveStartDate", "value": "2026/03/01"},
                        {"column": "PersonType", "value": "Employee"},
                        {"column": "LegalEmployer", "value": "Acme Corp"},
                        {"column": "BusinessUnit", "value": "US Operations"},
                        {"column": "CustomAttribute1", "value": "VIP"},
                    ]
                }],
                "control_columns": {},
            }],
            "description": "New hire import",
            "warnings": [],
        })

        client.send_message.side_effect = [
            make_gateway_response(resolver_json),
            make_gateway_response(gen_json),
        ]

        resolver = TemplateResolver(client, fbdi_kb)
        generator = FileGenerator(client, fbdi_kb)
        validator = FbdiValidator(fbdi_kb)

        resolved = resolver.resolve("Import new employee John Smith")
        file_def = generator.generate("Import new employee John Smith", resolved)
        validation = validator.validate(file_def)

        # CustomAttribute1 is not in the KB
        assert "CustomAttribute1" in validation.unknown_columns.get("HcmWorkerImport", [])
        assert len(validation.warnings) > 0
