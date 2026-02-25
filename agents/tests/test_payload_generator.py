"""Tests for the setup payload generator."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from otbi_agent.gateway_client import GatewayClient
from setup_agent.payload_generator import PayloadGenerator, _coerce_type
from setup_agent.schemas import ResolvedTask, RestPayload
from setup_agent.setup_knowledge_base import SetupKnowledgeBase
from tests.conftest import make_gateway_response


@pytest.fixture
def setup_kb() -> SetupKnowledgeBase:
    return SetupKnowledgeBase()


@pytest.fixture
def mock_client() -> MagicMock:
    client = MagicMock(spec=GatewayClient)
    client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
    return client


class TestPayloadGenerator:

    def test_generate_from_params_basic(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        gen = PayloadGenerator(mock_client, setup_kb)
        payload = gen.generate_from_params("INV_ORG", {
            "OrganizationCode": "DAL",
            "OrganizationName": "Dallas Plant",
            "ManagementBusinessUnitName": "US Manufacturing",
        })
        assert payload.task_id == "INV_ORG"
        assert payload.http_method == "POST"
        assert payload.payload["OrganizationCode"] == "DAL"
        assert payload.payload["OrganizationName"] == "Dallas Plant"
        assert "/inventoryOrganizations" in payload.endpoint

    def test_generate_from_params_defaults(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        gen = PayloadGenerator(mock_client, setup_kb)
        payload = gen.generate_from_params("INV_ORG", {
            "OrganizationCode": "DAL",
            "OrganizationName": "Dallas Plant",
            "ManagementBusinessUnitName": "US Manufacturing",
        })
        # Optional params with defaults should appear
        for p in setup_kb.find_task("INV_ORG").optional_params:
            if p.default is not None:
                assert p.name in payload.payload

    def test_generate_from_params_unknown_task(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        gen = PayloadGenerator(mock_client, setup_kb)
        with pytest.raises(ValueError, match="not found"):
            gen.generate_from_params("NONEXISTENT", {})

    def test_generate_from_params_endpoint_preserved(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        gen = PayloadGenerator(mock_client, setup_kb)
        payload = gen.generate_from_params("INV_UOM", {"UOMCode": "BX", "UnitOfMeasure": "Box"})
        assert payload.endpoint.startswith("/fscmRestApi/")

    def test_generate_llm(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        payload_json = json.dumps({
            "task_id": "INV_ORG",
            "task_name": "Create Inventory Organization",
            "http_method": "POST",
            "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
            "payload": {"OrganizationCode": "DAL", "OrganizationName": "Dallas Plant"},
            "description": "Creates a new inventory organization",
        })
        mock_client.send_message.return_value = make_gateway_response(payload_json)

        gen = PayloadGenerator(mock_client, setup_kb)
        task = ResolvedTask(
            task_id="INV_ORG",
            task_name="Create Inventory Organization",
            module="scm_inventory",
            extracted_params={"OrganizationCode": "DAL"},
            reasoning="test",
        )
        result = gen.generate(task, "Create Dallas Plant")
        assert result.task_id == "INV_ORG"
        assert result.payload["OrganizationCode"] == "DAL"

    def test_generate_strips_markdown(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        payload_json = "```json\n" + json.dumps({
            "task_id": "INV_ORG",
            "task_name": "Create Inventory Organization",
            "http_method": "POST",
            "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
            "payload": {"OrganizationCode": "DAL"},
            "description": "Creates org",
        }) + "\n```"
        mock_client.send_message.return_value = make_gateway_response(payload_json)

        gen = PayloadGenerator(mock_client, setup_kb)
        task = ResolvedTask(
            task_id="INV_ORG", task_name="X", module="scm_inventory",
            extracted_params={}, reasoning="test",
        )
        result = gen.generate(task, "any")
        assert result.task_id == "INV_ORG"


class TestCoerceType:

    def test_integer(self) -> None:
        assert _coerce_type("42", "integer") == 42

    def test_number(self) -> None:
        assert _coerce_type("3.14", "number") == pytest.approx(3.14)

    def test_boolean_true(self) -> None:
        assert _coerce_type("true", "boolean") is True

    def test_boolean_false(self) -> None:
        assert _coerce_type("false", "boolean") is False

    def test_boolean_already_bool(self) -> None:
        assert _coerce_type(True, "boolean") is True

    def test_string(self) -> None:
        assert _coerce_type(42, "string") == "42"
