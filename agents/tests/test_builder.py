"""Tests for the analysis builder."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from knowledge_base import KnowledgeBase
from otbi_agent.analysis_builder import AnalysisBuilder
from otbi_agent.gateway_client import GatewayClient
from otbi_agent.schemas import ResolverResult
from tests.conftest import make_gateway_response


@pytest.fixture
def builder(kb: KnowledgeBase) -> AnalysisBuilder:
    client = MagicMock(spec=GatewayClient)
    client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
    return AnalysisBuilder(client, kb)


@pytest.fixture
def resolved_ap_invoices() -> ResolverResult:
    return ResolverResult(
        module="financials",
        subject_area_id="oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
        subject_area_display_name="AP Invoices - Transactions",
        relevant_columns=["InvoiceNumber", "InvoiceAmount", "VendorName", "PaymentStatusFlag"],
        reasoning="Open invoices by supplier",
        confidence=0.95,
    )


class TestAnalysisBuilder:

    def test_build_ap_invoice_analysis(
        self, builder: AnalysisBuilder, resolved_ap_invoices: ResolverResult
    ) -> None:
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
            ],
            "sorting": [{"column": "InvoiceAmount", "direction": "DESC"}],
            "grouping": ["VendorName"],
            "description": "Open invoices over $10K by supplier",
        })
        builder.client.send_message.return_value = make_gateway_response(analysis_json)

        analysis = builder.build(
            "Show me all open invoices over $10,000 by supplier",
            resolved_ap_invoices,
        )
        assert analysis.subject_area == resolved_ap_invoices.subject_area_id
        assert len(analysis.columns) == 3
        assert analysis.filters[0].operator.value == "="
        assert analysis.sorting[0].direction.value == "DESC"
        assert "VendorName" in analysis.grouping

    def test_build_with_between_filter(
        self, builder: AnalysisBuilder, resolved_ap_invoices: ResolverResult
    ) -> None:
        analysis_json = json.dumps({
            "subject_area": "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "subject_area_display_name": "AP Invoices - Transactions",
            "columns": [
                {"name": "InvoiceNumber", "display_name": "Invoice Number"},
            ],
            "filters": [
                {
                    "column": "InvoiceDate",
                    "operator": "BETWEEN",
                    "values": [
                        "TIMESTAMPADD(SQL_TSI_DAY,-90,CURRENT_DATE)",
                        "CURRENT_DATE",
                    ],
                }
            ],
            "sorting": [],
            "grouping": [],
            "description": "Invoices from last 90 days",
        })
        builder.client.send_message.return_value = make_gateway_response(analysis_json)

        analysis = builder.build("Invoices from last 90 days", resolved_ap_invoices)
        assert analysis.filters[0].operator.value == "BETWEEN"
        assert len(analysis.filters[0].values) == 2

    def test_build_with_markdown_fences(
        self, builder: AnalysisBuilder, resolved_ap_invoices: ResolverResult
    ) -> None:
        raw = '```json\n' + json.dumps({
            "subject_area": "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "subject_area_display_name": "AP Invoices",
            "columns": [{"name": "InvoiceNumber", "display_name": "Invoice #"}],
            "filters": [],
            "sorting": [],
            "grouping": [],
            "description": "All invoices",
        }) + '\n```'
        builder.client.send_message.return_value = make_gateway_response(raw)

        analysis = builder.build("Show all invoices", resolved_ap_invoices)
        assert analysis.subject_area is not None

    def test_build_invalid_json_raises(
        self, builder: AnalysisBuilder, resolved_ap_invoices: ResolverResult
    ) -> None:
        builder.client.send_message.return_value = make_gateway_response("not json")
        with pytest.raises(json.JSONDecodeError):
            builder.build("test", resolved_ap_invoices)

    def test_system_prompt_contains_columns(
        self, builder: AnalysisBuilder, resolved_ap_invoices: ResolverResult
    ) -> None:
        analysis_json = json.dumps({
            "subject_area": "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "subject_area_display_name": "AP Invoices",
            "columns": [{"name": "InvoiceNumber", "display_name": "Invoice #"}],
            "filters": [],
            "sorting": [],
            "grouping": [],
            "description": "test",
        })
        builder.client.send_message.return_value = make_gateway_response(analysis_json)

        builder.build("test", resolved_ap_invoices)

        call_args = builder.client.send_message.call_args
        system = call_args.kwargs.get("system") or call_args[1].get("system") or call_args[0][0]
        assert "InvoiceAmount" in system
        assert "VendorName" in system

    def test_build_with_unknown_subject_area(self, builder: AnalysisBuilder) -> None:
        """When subject area isn't in KB, builder still works (uses LLM knowledge)."""
        resolved = ResolverResult(
            module="financials",
            subject_area_id="oracle.apps.fscm.model.analytics.applicationModule.UnknownAM",
            subject_area_display_name="Unknown Area",
            relevant_columns=["Col1"],
            reasoning="unknown",
            confidence=0.4,
        )
        analysis_json = json.dumps({
            "subject_area": "oracle.apps.fscm.model.analytics.applicationModule.UnknownAM",
            "subject_area_display_name": "Unknown Area",
            "columns": [{"name": "Col1", "display_name": "Column 1"}],
            "filters": [],
            "sorting": [],
            "grouping": [],
            "description": "Unknown analysis",
        })
        builder.client.send_message.return_value = make_gateway_response(analysis_json)

        analysis = builder.build("test unknown", resolved)
        assert analysis.subject_area == resolved.subject_area_id
