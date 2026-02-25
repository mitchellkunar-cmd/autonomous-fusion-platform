"""End-to-end tests with mocked gateway."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from knowledge_base import KnowledgeBase
from otbi_agent.analysis_builder import AnalysisBuilder
from otbi_agent.gateway_client import GatewayClient
from otbi_agent.kb_updater import KBUpdater
from otbi_agent.subject_area_resolver import SubjectAreaResolver
from otbi_agent.validator import Validator
from tests.conftest import make_gateway_response


class TestEndToEnd:

    def _setup_mock_client(self) -> MagicMock:
        client = MagicMock(spec=GatewayClient)
        client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
        return client

    def test_full_pipeline_ap_invoices(self, kb: KnowledgeBase) -> None:
        """Full pipeline: resolve → build → validate for AP invoices query."""
        client = self._setup_mock_client()

        # Mock resolver response
        resolver_json = json.dumps({
            "module": "financials",
            "subject_area_id": "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "subject_area_display_name": "AP Invoices - Transactions",
            "relevant_columns": ["VendorName", "InvoiceAmount", "PaymentStatusFlag", "InvoiceDate"],
            "reasoning": "Open invoices by supplier",
            "confidence": 0.95,
        })

        # Mock builder response
        analysis_json = json.dumps({
            "subject_area": "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "subject_area_display_name": "AP Invoices - Transactions",
            "columns": [
                {"name": "VendorName", "display_name": "Supplier Name"},
                {"name": "InvoiceNumber", "display_name": "Invoice Number"},
                {"name": "InvoiceAmount", "display_name": "Invoice Amount", "aggregation": "SUM"},
            ],
            "filters": [
                {"column": "PaymentStatusFlag", "operator": "=", "values": ["N"]},
                {"column": "InvoiceAmount", "operator": ">", "values": ["10000"]},
                {
                    "column": "InvoiceDate",
                    "operator": "BETWEEN",
                    "values": ["TIMESTAMPADD(SQL_TSI_DAY,-90,CURRENT_DATE)", "CURRENT_DATE"],
                },
            ],
            "sorting": [{"column": "InvoiceAmount", "direction": "DESC"}],
            "grouping": ["VendorName"],
            "description": "Open AP invoices over $10K from last 90 days by supplier",
        })

        client.send_message.side_effect = [
            make_gateway_response(resolver_json),
            make_gateway_response(analysis_json),
        ]

        # Run pipeline
        resolver = SubjectAreaResolver(client, kb)
        builder = AnalysisBuilder(client, kb)
        validator = Validator(kb)

        resolved = resolver.resolve("Show me all open invoices over $10,000 by supplier for the last 90 days")
        analysis = builder.build("Show me all open invoices over $10,000 by supplier for the last 90 days", resolved)
        validation = validator.validate(analysis)

        assert resolved.module == "financials"
        assert resolved.confidence > 0.9
        assert analysis.subject_area == resolved.subject_area_id
        assert len(analysis.columns) == 3
        assert len(analysis.filters) == 3
        assert validation.valid
        assert validation.unknown_columns == []

    def test_full_pipeline_with_unknown_columns(self, kb: KnowledgeBase) -> None:
        """Pipeline where Claude returns columns not in KB → validation warns."""
        client = self._setup_mock_client()

        resolver_json = json.dumps({
            "module": "hcm",
            "subject_area_id": "oracle.apps.hcm.model.analytics.applicationModule.WorkforceManagementAM",
            "subject_area_display_name": "Workforce Management",
            "relevant_columns": ["DisplayName", "DepartmentName"],
            "reasoning": "Headcount report",
            "confidence": 0.9,
        })

        analysis_json = json.dumps({
            "subject_area": "oracle.apps.hcm.model.analytics.applicationModule.WorkforceManagementAM",
            "subject_area_display_name": "Workforce Management",
            "columns": [
                {"name": "DepartmentName", "display_name": "Department"},
                {"name": "HeadcountMetric", "display_name": "Headcount", "aggregation": "COUNT"},
            ],
            "filters": [
                {"column": "AssignmentStatusType", "operator": "=", "values": ["ACTIVE"]},
            ],
            "sorting": [{"column": "HeadcountMetric", "direction": "DESC"}],
            "grouping": ["DepartmentName"],
            "description": "Active headcount by department",
        })

        client.send_message.side_effect = [
            make_gateway_response(resolver_json),
            make_gateway_response(analysis_json),
        ]

        resolver = SubjectAreaResolver(client, kb)
        builder = AnalysisBuilder(client, kb)
        validator = Validator(kb)

        resolved = resolver.resolve("Show me headcount by department")
        analysis = builder.build("Show me headcount by department", resolved)
        validation = validator.validate(analysis)

        # HeadcountMetric is not in the KB
        assert not validation.valid
        assert "HeadcountMetric" in validation.unknown_columns
        assert len(validation.warnings) > 0

    def test_cli_main_function(self, kb: KnowledgeBase, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test the CLI main function parses args correctly."""
        from otbi_agent.__main__ import main

        client = self._setup_mock_client()

        resolver_json = json.dumps({
            "module": "financials",
            "subject_area_id": "oracle.apps.fscm.model.analytics.applicationModule.FinGlBalanceAM",
            "subject_area_display_name": "GL Balances",
            "relevant_columns": ["LedgerName", "PeriodName"],
            "reasoning": "GL balance query",
            "confidence": 0.8,
        })
        analysis_json = json.dumps({
            "subject_area": "oracle.apps.fscm.model.analytics.applicationModule.FinGlBalanceAM",
            "subject_area_display_name": "GL Balances",
            "columns": [{"name": "LedgerName", "display_name": "Ledger"}],
            "filters": [],
            "sorting": [],
            "grouping": [],
            "description": "GL balances",
        })

        # Monkey-patch GatewayClient to return our mock
        monkeypatch.setattr(
            "otbi_agent.__main__.GatewayClient",
            lambda **kwargs: client,
        )
        client.send_message.side_effect = [
            make_gateway_response(resolver_json),
            make_gateway_response(analysis_json),
        ]

        exit_code = main(["--json", "Show me GL balances"])
        assert exit_code == 0
