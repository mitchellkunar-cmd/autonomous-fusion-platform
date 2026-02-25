"""Tests for the setup task resolver."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from otbi_agent.gateway_client import GatewayClient
from setup_agent.setup_knowledge_base import SetupKnowledgeBase
from setup_agent.task_resolver import TaskResolver
from tests.conftest import make_gateway_response


@pytest.fixture
def setup_kb() -> SetupKnowledgeBase:
    return SetupKnowledgeBase()


@pytest.fixture
def mock_client() -> MagicMock:
    client = MagicMock(spec=GatewayClient)
    client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
    return client


class TestTaskResolver:

    def test_resolve_inventory_org(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolver_json = json.dumps({
            "tasks": [{
                "task_id": "INV_ORG",
                "task_name": "Create Inventory Organization",
                "module": "scm_inventory",
                "extracted_params": {
                    "OrganizationCode": "DAL",
                    "OrganizationName": "Dallas Plant",
                    "ManagementBusinessUnitName": "US Manufacturing",
                    "ItemMasterOrganizationCode": "AUS",
                },
                "reasoning": "User wants to create a new inventory organization",
            }],
            "dependency_chain": ["INV_ORG"],
            "confidence": 0.95,
            "reasoning": "Single task: create inventory organization",
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TaskResolver(mock_client, setup_kb)
        result = resolver.resolve(
            "Create a new inventory organization called Dallas Plant in business unit US Manufacturing"
        )

        assert len(result.tasks) == 1
        assert result.tasks[0].task_id == "INV_ORG"
        assert result.tasks[0].extracted_params["OrganizationName"] == "Dallas Plant"
        assert result.confidence > 0.9

    def test_resolve_multi_task(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolver_json = json.dumps({
            "tasks": [
                {
                    "task_id": "INV_ORG",
                    "task_name": "Create Inventory Organization",
                    "module": "scm_inventory",
                    "extracted_params": {"OrganizationCode": "DAL", "OrganizationName": "Dallas Plant"},
                    "reasoning": "Create the org first",
                },
                {
                    "task_id": "INV_SUBINV",
                    "task_name": "Create Subinventory",
                    "module": "scm_inventory",
                    "extracted_params": {"SubinventoryCode": "FG", "SubinventoryDescription": "Finished Goods"},
                    "reasoning": "Then create subinventory",
                },
            ],
            "dependency_chain": ["INV_ORG", "INV_SUBINV"],
            "confidence": 0.9,
            "reasoning": "Org + subinventory setup",
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TaskResolver(mock_client, setup_kb)
        result = resolver.resolve("Create Dallas Plant with a Finished Goods subinventory")

        assert len(result.tasks) == 2
        assert result.dependency_chain == ["INV_ORG", "INV_SUBINV"]

    def test_resolve_financials(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolver_json = json.dumps({
            "tasks": [{
                "task_id": "FIN_AP_TERMS",
                "task_name": "Create AP Payment Terms",
                "module": "erp_financials",
                "extracted_params": {"TermsName": "Net 45", "DueDays": 45},
                "reasoning": "User wants to create payment terms",
            }],
            "dependency_chain": ["FIN_AP_TERMS"],
            "confidence": 0.92,
            "reasoning": "Single payment terms creation",
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TaskResolver(mock_client, setup_kb)
        result = resolver.resolve("Create payment terms Net 45 with 45 day due date")

        assert result.tasks[0].task_id == "FIN_AP_TERMS"
        assert result.tasks[0].extracted_params["DueDays"] == 45

    def test_resolve_strips_markdown_fences(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolver_json = "```json\n" + json.dumps({
            "tasks": [{
                "task_id": "INV_UOM",
                "task_name": "Manage Units of Measure",
                "module": "scm_inventory",
                "extracted_params": {"UOMCode": "BX", "UnitOfMeasure": "Box"},
                "reasoning": "New UOM",
            }],
            "dependency_chain": ["INV_UOM"],
            "confidence": 0.8,
            "reasoning": "UOM setup",
        }) + "\n```"
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TaskResolver(mock_client, setup_kb)
        result = resolver.resolve("Add Box as a new unit of measure")
        assert result.tasks[0].task_id == "INV_UOM"

    def test_resolve_invalid_json_raises(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        mock_client.send_message.return_value = make_gateway_response("not json")

        resolver = TaskResolver(mock_client, setup_kb)
        with pytest.raises(json.JSONDecodeError):
            resolver.resolve("some query")

    def test_system_prompt_contains_task_summary(
        self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase
    ) -> None:
        resolver_json = json.dumps({
            "tasks": [{"task_id": "INV_ORG", "task_name": "X", "module": "scm_inventory",
                        "extracted_params": {}, "reasoning": "x"}],
            "dependency_chain": ["INV_ORG"],
            "confidence": 0.5,
            "reasoning": "test",
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TaskResolver(mock_client, setup_kb)
        resolver.resolve("any query")

        call_args = mock_client.send_message.call_args
        system_prompt = call_args.kwargs.get("system", call_args.args[0] if call_args.args else "")
        assert "INV_ORG" in system_prompt
        assert "FIN_LEDGER" in system_prompt
