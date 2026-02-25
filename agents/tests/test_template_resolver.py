"""Tests for the FBDI template resolver."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.template_resolver import TemplateResolver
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


class TestTemplateResolver:

    def test_resolve_inventory_transaction(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        resolver_json = json.dumps({
            "module": "scm",
            "template_id": "InvTransactionsInterface",
            "template_display_name": "Inventory Transactions Import",
            "relevant_sheets": ["InvTransactionsInterface"],
            "reasoning": "User wants to move inventory between subinventories",
            "confidence": 0.95,
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TemplateResolver(mock_client, fbdi_kb)
        result = resolver.resolve("Transfer 500 units of AS54888 from Austin to Dallas")

        assert result.module == "scm"
        assert result.template_id == "InvTransactionsInterface"
        assert result.confidence > 0.9

    def test_resolve_ap_invoice(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        resolver_json = json.dumps({
            "module": "financials",
            "template_id": "ApInvoicesInterface",
            "template_display_name": "AP Invoices Import",
            "relevant_sheets": ["ApInvoicesInterface", "ApInvoiceLinesInterface"],
            "reasoning": "User wants to import supplier invoices",
            "confidence": 0.92,
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TemplateResolver(mock_client, fbdi_kb)
        result = resolver.resolve("Import AP invoices for Acme Corp totaling $50,000")

        assert result.module == "financials"
        assert result.template_id == "ApInvoicesInterface"
        assert len(result.relevant_sheets) == 2

    def test_resolve_worker_import(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        resolver_json = json.dumps({
            "module": "hcm",
            "template_id": "HcmWorkerImport",
            "template_display_name": "Worker Import",
            "relevant_sheets": ["HcmWorkerImport"],
            "reasoning": "User wants to import new employee records",
            "confidence": 0.88,
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TemplateResolver(mock_client, fbdi_kb)
        result = resolver.resolve("Create new employee records for 10 hires in Engineering")

        assert result.module == "hcm"
        assert result.template_id == "HcmWorkerImport"

    def test_resolve_strips_markdown_fences(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        resolver_json = "```json\n" + json.dumps({
            "module": "scm",
            "template_id": "EgpItemInterface",
            "template_display_name": "Item Import",
            "relevant_sheets": ["EgpItemInterface"],
            "reasoning": "Item master import",
            "confidence": 0.9,
        }) + "\n```"
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TemplateResolver(mock_client, fbdi_kb)
        result = resolver.resolve("Import new items into the product master")
        assert result.template_id == "EgpItemInterface"

    def test_resolve_invalid_json_raises(self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase) -> None:
        mock_client.send_message.return_value = make_gateway_response("not valid json")

        resolver = TemplateResolver(mock_client, fbdi_kb)
        with pytest.raises(json.JSONDecodeError):
            resolver.resolve("some query")

    def test_system_prompt_contains_template_summary(
        self, mock_client: MagicMock, fbdi_kb: FbdiKnowledgeBase
    ) -> None:
        resolver_json = json.dumps({
            "module": "scm",
            "template_id": "InvTransactionsInterface",
            "template_display_name": "Inventory Transactions Import",
            "relevant_sheets": ["InvTransactionsInterface"],
            "reasoning": "test",
            "confidence": 0.5,
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TemplateResolver(mock_client, fbdi_kb)
        resolver.resolve("any query")

        call_args = mock_client.send_message.call_args
        system_prompt = call_args.kwargs.get("system", call_args.args[0] if call_args.args else "")
        assert "InvTransactionsInterface" in system_prompt
        assert "ApInvoicesInterface" in system_prompt
