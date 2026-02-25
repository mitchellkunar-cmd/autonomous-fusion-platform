"""Tests for the subject area resolver."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from knowledge_base import KnowledgeBase
from otbi_agent.gateway_client import GatewayClient
from otbi_agent.subject_area_resolver import SubjectAreaResolver
from tests.conftest import make_gateway_response


@pytest.fixture
def resolver(kb: KnowledgeBase) -> SubjectAreaResolver:
    client = MagicMock(spec=GatewayClient)
    # Use the real extract_text method
    client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
    return SubjectAreaResolver(client, kb)


class TestSubjectAreaResolver:

    def test_resolve_financials_query(self, resolver: SubjectAreaResolver) -> None:
        result_json = json.dumps({
            "module": "financials",
            "subject_area_id": "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "subject_area_display_name": "AP Invoices - Transactions",
            "relevant_columns": ["InvoiceNumber", "InvoiceAmount", "VendorName"],
            "reasoning": "Query about open invoices maps to AP Invoices subject area",
            "confidence": 0.95,
        })
        resolver.client.send_message.return_value = make_gateway_response(result_json)

        result = resolver.resolve("Show me all open invoices over $10,000")
        assert result.module == "financials"
        assert "FinApInvoiceAM" in result.subject_area_id
        assert result.confidence == 0.95

    def test_resolve_hcm_query(self, resolver: SubjectAreaResolver) -> None:
        result_json = json.dumps({
            "module": "hcm",
            "subject_area_id": "oracle.apps.hcm.model.analytics.applicationModule.WorkforceManagementAM",
            "subject_area_display_name": "Workforce Management - Worker Assignment",
            "relevant_columns": ["DisplayName", "DepartmentName"],
            "reasoning": "Headcount by department maps to Workforce Management",
            "confidence": 0.9,
        })
        resolver.client.send_message.return_value = make_gateway_response(result_json)

        result = resolver.resolve("Show me headcount by department")
        assert result.module == "hcm"
        assert "WorkforceManagement" in result.subject_area_id

    def test_resolve_with_markdown_fences(self, resolver: SubjectAreaResolver) -> None:
        result_json = '```json\n' + json.dumps({
            "module": "procurement",
            "subject_area_id": "oracle.apps.fscm.model.analytics.applicationModule.PrcPoHeaderAM",
            "subject_area_display_name": "Purchase Orders",
            "relevant_columns": ["PONumber", "VendorName"],
            "reasoning": "Open PO query",
            "confidence": 0.85,
        }) + '\n```'
        resolver.client.send_message.return_value = make_gateway_response(result_json)

        result = resolver.resolve("Show me open POs")
        assert result.module == "procurement"

    def test_resolve_invalid_json_raises(self, resolver: SubjectAreaResolver) -> None:
        resolver.client.send_message.return_value = make_gateway_response("not valid json")
        with pytest.raises(json.JSONDecodeError):
            resolver.resolve("test query")

    def test_system_prompt_contains_kb_summary(self, resolver: SubjectAreaResolver) -> None:
        result_json = json.dumps({
            "module": "financials",
            "subject_area_id": "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "subject_area_display_name": "AP Invoices",
            "relevant_columns": [],
            "reasoning": "test",
            "confidence": 0.5,
        })
        resolver.client.send_message.return_value = make_gateway_response(result_json)

        resolver.resolve("test")

        # Check the system prompt passed to send_message
        call_args = resolver.client.send_message.call_args
        system = call_args.kwargs.get("system") or call_args[1].get("system") or call_args[0][0]
        assert "oracle.apps" in system
        assert "Financials" in system

    def test_low_confidence_for_unclear_query(self, resolver: SubjectAreaResolver) -> None:
        result_json = json.dumps({
            "module": "financials",
            "subject_area_id": "oracle.apps.fscm.model.analytics.applicationModule.FinGlBalanceAM",
            "subject_area_display_name": "GL Balances",
            "relevant_columns": [],
            "reasoning": "Unclear query, best guess",
            "confidence": 0.3,
        })
        resolver.client.send_message.return_value = make_gateway_response(result_json)

        result = resolver.resolve("show me stuff")
        assert result.confidence < 0.5
