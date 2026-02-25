"""Tests for the setup plan generator."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from otbi_agent.gateway_client import GatewayClient
from setup_agent.plan_generator import PlanGenerator
from setup_agent.schemas import ResolvedTask, ResolverResult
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


def _make_resolved(tasks: list[dict], chain: list[str]) -> ResolverResult:
    resolved_tasks = [
        ResolvedTask(
            task_id=t["task_id"],
            task_name=t.get("task_name", t["task_id"]),
            module=t.get("module", "scm_inventory"),
            extracted_params=t.get("params", {}),
            reasoning="test",
        )
        for t in tasks
    ]
    return ResolverResult(
        tasks=resolved_tasks,
        dependency_chain=chain,
        confidence=0.9,
        reasoning="test",
    )


class TestPlanGeneratorSimple:

    def test_simple_plan_single_task(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolved = _make_resolved(
            [{"task_id": "INV_ORG", "params": {"OrganizationCode": "DAL", "OrganizationName": "Dallas Plant", "ManagementBusinessUnitName": "US Mfg"}}],
            ["INV_ORG"],
        )
        gen = PlanGenerator(mock_client, setup_kb)
        plan = gen.generate_simple_plan("Create Dallas Plant", resolved)

        assert plan.dry_run is True
        assert plan.total_api_calls >= 1
        assert plan.steps[0].task_id == "INV_ORG"
        assert plan.steps[0].rest_payload.payload["OrganizationCode"] == "DAL"

    def test_simple_plan_multi_task_ordering(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolved = _make_resolved(
            [
                {"task_id": "INV_ORG", "params": {"OrganizationCode": "DAL", "OrganizationName": "Dallas", "ManagementBusinessUnitName": "US"}},
                {"task_id": "INV_SUBINV", "params": {"SubinventoryCode": "FG", "OrganizationCode": "DAL", "SubinventoryDescription": "Finished Goods"}},
            ],
            ["INV_ORG", "INV_SUBINV"],
        )
        gen = PlanGenerator(mock_client, setup_kb)
        plan = gen.generate_simple_plan("Create org + subinv", resolved)

        assert plan.dry_run is True
        ids = [s.task_id for s in plan.steps]
        assert ids.index("INV_ORG") < ids.index("INV_SUBINV")

    def test_simple_plan_includes_transitive_deps(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolved = _make_resolved(
            [{"task_id": "INV_LOCATOR", "params": {"LocatorName": "A1"}}],
            ["INV_LOCATOR"],
        )
        gen = PlanGenerator(mock_client, setup_kb)
        plan = gen.generate_simple_plan("Create locator", resolved)

        ids = [s.task_id for s in plan.steps]
        assert "INV_ORG" in ids
        assert "INV_SUBINV" in ids
        assert "INV_LOCATOR" in ids

    def test_simple_plan_modules_populated(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolved = _make_resolved(
            [{"task_id": "INV_ORG", "params": {"OrganizationCode": "X", "OrganizationName": "X", "ManagementBusinessUnitName": "X"}}],
            ["INV_ORG"],
        )
        gen = PlanGenerator(mock_client, setup_kb)
        plan = gen.generate_simple_plan("Create org", resolved)

        assert "scm_inventory" in plan.estimated_modules

    def test_simple_plan_always_dry_run(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        resolved = _make_resolved(
            [{"task_id": "INV_UOM", "params": {"UOMCode": "BX", "UnitOfMeasure": "Box"}}],
            ["INV_UOM"],
        )
        gen = PlanGenerator(mock_client, setup_kb)
        plan = gen.generate_simple_plan("Add UOM", resolved)
        assert plan.dry_run is True


class TestPlanGeneratorLLM:

    def test_generate_plan_via_llm(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        plan_json = json.dumps({
            "plan_name": "Inventory Setup",
            "description": "Set up new inventory org",
            "steps": [{
                "step_number": 1,
                "task_id": "INV_ORG",
                "task_name": "Create Inventory Organization",
                "description": "Create the org",
                "rest_payload": {
                    "task_id": "INV_ORG",
                    "task_name": "Create Inventory Organization",
                    "http_method": "POST",
                    "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
                    "payload": {"OrganizationCode": "DAL"},
                    "description": "Create org",
                },
                "expected_result": "Org created",
                "rollback_approach": "Delete the org",
                "dependencies_met": True,
            }],
            "total_api_calls": 1,
            "estimated_modules": ["scm_inventory"],
            "warnings": [],
        })
        mock_client.send_message.return_value = make_gateway_response(plan_json)

        resolved = _make_resolved([{"task_id": "INV_ORG"}], ["INV_ORG"])
        gen = PlanGenerator(mock_client, setup_kb)
        plan = gen.generate_plan("Create Dallas Plant", resolved)

        assert plan.dry_run is True
        assert plan.plan_name == "Inventory Setup"
        assert len(plan.steps) == 1
        assert plan.steps[0].task_id == "INV_ORG"

    def test_generate_plan_strips_fences(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        plan_json = "```json\n" + json.dumps({
            "plan_name": "Test",
            "description": "Test",
            "steps": [{
                "step_number": 1, "task_id": "INV_UOM", "task_name": "UOM",
                "description": "x", "rest_payload": {
                    "task_id": "INV_UOM", "task_name": "UOM", "http_method": "POST",
                    "endpoint": "/fscmRestApi/resources/11.13.18.05/unitsOfMeasure",
                    "payload": {}, "description": "x",
                },
                "expected_result": "ok", "rollback_approach": "delete",
                "dependencies_met": True,
            }],
            "total_api_calls": 1, "estimated_modules": [], "warnings": [],
        }) + "\n```"
        mock_client.send_message.return_value = make_gateway_response(plan_json)

        resolved = _make_resolved([{"task_id": "INV_UOM"}], ["INV_UOM"])
        gen = PlanGenerator(mock_client, setup_kb)
        plan = gen.generate_plan("Add UOM", resolved)
        assert plan.steps[0].task_id == "INV_UOM"
