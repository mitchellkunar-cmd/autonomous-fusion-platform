"""Tests for the test plan generator."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from otbi_agent.gateway_client import GatewayClient
from test_agent.schemas import TestType
from test_agent.test_plan_generator import TestPlanGenerator
from tests.conftest import make_gateway_response


@pytest.fixture
def mock_client() -> MagicMock:
    client = MagicMock(spec=GatewayClient)
    client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
    return client


def _sample_plan() -> dict:
    return {
        "plan_name": "Inventory Setup",
        "description": "Set up inventory org and subinventory",
        "steps": [
            {
                "step_number": 1,
                "task_id": "INV_ORG",
                "task_name": "Create Inventory Organization",
                "description": "Create the org",
                "rest_payload": {
                    "task_id": "INV_ORG",
                    "http_method": "POST",
                    "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
                    "payload": {"OrganizationCode": "DAL", "OrganizationName": "Dallas Plant"},
                    "description": "Create org",
                },
            },
            {
                "step_number": 2,
                "task_id": "INV_SUBINV",
                "task_name": "Create Subinventory",
                "description": "Create subinventory",
                "rest_payload": {
                    "task_id": "INV_SUBINV",
                    "http_method": "POST",
                    "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations/1/child/Subinventories",
                    "payload": {"SubinventoryCode": "FG", "OrgId": "{{step_1_OrganizationId}}"},
                    "description": "Create sub",
                },
            },
        ],
        "total_api_calls": 2,
        "estimated_modules": ["scm_inventory"],
        "dry_run": True,
    }


class TestSimplePlanGeneration:

    def test_generates_tests_for_each_step(self) -> None:
        gen = TestPlanGenerator(MagicMock())
        plan = gen.generate_simple(_sample_plan())
        assert plan.total_tests == 2

    def test_test_ids_match_tasks(self) -> None:
        gen = TestPlanGenerator(MagicMock())
        plan = gen.generate_simple(_sample_plan())
        ids = [s.test_case.test_id for s in plan.steps]
        assert "SETUP_INV_ORG_EXISTS" in ids
        assert "SETUP_INV_SUBINV_EXISTS" in ids

    def test_expected_values_populated(self) -> None:
        gen = TestPlanGenerator(MagicMock())
        plan = gen.generate_simple(_sample_plan())
        org_step = next(s for s in plan.steps if s.test_case.test_id == "SETUP_INV_ORG_EXISTS")
        assert org_step.test_case.expected_values["OrganizationCode"] == "DAL"

    def test_placeholder_values_excluded(self) -> None:
        gen = TestPlanGenerator(MagicMock())
        plan = gen.generate_simple(_sample_plan())
        sub_step = next(s for s in plan.steps if s.test_case.test_id == "SETUP_INV_SUBINV_EXISTS")
        assert "OrgId" not in sub_step.test_case.expected_values

    def test_modules_populated(self) -> None:
        gen = TestPlanGenerator(MagicMock())
        plan = gen.generate_simple(_sample_plan())
        assert "scm_inventory" in plan.estimated_modules

    def test_source_type(self) -> None:
        gen = TestPlanGenerator(MagicMock())
        plan = gen.generate_simple(_sample_plan())
        assert plan.source_type == TestType.SETUP_CONFIG

    def test_query_params_from_code_fields(self) -> None:
        gen = TestPlanGenerator(MagicMock())
        plan = gen.generate_simple(_sample_plan())
        org_step = next(s for s in plan.steps if "INV_ORG" in s.test_case.test_id)
        # OrganizationCode and OrganizationName both contain "code"/"name"
        assert "q" in org_step.test_case.query_params


class TestLLMPlanGeneration:

    def test_generate_from_llm(self, mock_client: MagicMock) -> None:
        llm_response = json.dumps({
            "plan_name": "Validation Plan",
            "description": "Validate inventory setup",
            "steps": [{
                "step_number": 1,
                "test_id": "SETUP_INV_ORG_EXISTS",
                "test_name": "Verify org exists",
                "description": "Check org",
                "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
                "query_params": {"q": "OrganizationCode='DAL'"},
                "expected_values": {"OrganizationCode": "DAL"},
                "pass_criteria": "Org exists",
                "rationale": "Must verify org creation",
            }],
            "total_tests": 1,
            "estimated_modules": ["scm_inventory"],
        })
        mock_client.send_message.return_value = make_gateway_response(llm_response)

        gen = TestPlanGenerator(mock_client)
        plan = gen.generate_from_setup_plan(_sample_plan())
        assert plan.total_tests == 1
        assert plan.steps[0].test_case.test_id == "SETUP_INV_ORG_EXISTS"

    def test_strips_markdown_fences(self, mock_client: MagicMock) -> None:
        llm_response = "```json\n" + json.dumps({
            "plan_name": "Test",
            "description": "Test",
            "steps": [{
                "step_number": 1, "test_id": "T1", "test_name": "T", "description": "T",
                "endpoint": "/test", "query_params": {}, "expected_values": {},
                "pass_criteria": "ok", "rationale": "test",
            }],
            "total_tests": 1,
            "estimated_modules": [],
        }) + "\n```"
        mock_client.send_message.return_value = make_gateway_response(llm_response)

        gen = TestPlanGenerator(mock_client)
        plan = gen.generate_from_setup_plan(_sample_plan())
        assert plan.total_tests == 1
