"""End-to-end tests for the setup agent pipeline."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from otbi_agent.gateway_client import GatewayClient
from setup_agent.dependency_engine import DependencyEngine
from setup_agent.plan_generator import PlanGenerator
from setup_agent.schemas import ResolvedTask, ResolverResult
from setup_agent.setup_knowledge_base import SetupKnowledgeBase
from setup_agent.task_resolver import TaskResolver
from setup_agent.validator import SetupValidator
from tests.conftest import make_gateway_response


@pytest.fixture
def setup_kb() -> SetupKnowledgeBase:
    return SetupKnowledgeBase()


@pytest.fixture
def mock_client() -> MagicMock:
    client = MagicMock(spec=GatewayClient)
    client.extract_text.side_effect = lambda resp: GatewayClient.extract_text(None, resp)
    return client


class TestSetupE2E:

    def test_full_pipeline_simple(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        """End-to-end: resolve → dependency check → simple plan → validate."""
        # Step 1: Mock the resolver LLM call
        resolver_json = json.dumps({
            "tasks": [{
                "task_id": "INV_ORG",
                "task_name": "Create Inventory Organization",
                "module": "scm_inventory",
                "extracted_params": {
                    "OrganizationCode": "DAL",
                    "OrganizationName": "Dallas Plant",
                    "ManagementBusinessUnitName": "US Manufacturing",
                    "LegalEntityName": "US Legal Entity",
                },
                "reasoning": "Create new org",
            }],
            "dependency_chain": ["INV_ORG"],
            "confidence": 0.95,
            "reasoning": "Single task",
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        # Step 1: Resolve
        resolver = TaskResolver(mock_client, setup_kb)
        resolved = resolver.resolve("Create a new inventory org called Dallas Plant")
        assert len(resolved.tasks) == 1

        # Step 2: Dependency check
        dep_engine = DependencyEngine(setup_kb)
        missing = dep_engine.validate_dependencies(resolved)
        assert missing == []

        # Step 3: Generate simple plan (no additional LLM call)
        plan_gen = PlanGenerator(mock_client, setup_kb)
        plan = plan_gen.generate_simple_plan("Create Dallas Plant", resolved)
        assert plan.dry_run is True
        assert plan.total_api_calls >= 1
        assert plan.steps[0].task_id == "INV_ORG"

        # Step 4: Validate
        validator = SetupValidator(setup_kb)
        validation = validator.validate_plan(plan)
        assert validation.valid

    def test_full_pipeline_multi_task(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        """End-to-end with multiple tasks and dependency chain."""
        resolver_json = json.dumps({
            "tasks": [
                {
                    "task_id": "INV_ORG",
                    "task_name": "Create Inventory Organization",
                    "module": "scm_inventory",
                    "extracted_params": {
                        "OrganizationCode": "DAL",
                        "OrganizationName": "Dallas Plant",
                        "ManagementBusinessUnitName": "US Manufacturing",
                        "LegalEntityName": "US Legal Entity",
                    },
                    "reasoning": "Create org first",
                },
                {
                    "task_id": "INV_SUBINV",
                    "task_name": "Create Subinventory",
                    "module": "scm_inventory",
                    "extracted_params": {
                        "SubinventoryCode": "FG",
                        "SubinventoryDescription": "Finished Goods",
                    },
                    "reasoning": "Then create subinventory",
                },
            ],
            "dependency_chain": ["INV_ORG", "INV_SUBINV"],
            "confidence": 0.9,
            "reasoning": "Org + subinventory",
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TaskResolver(mock_client, setup_kb)
        resolved = resolver.resolve("Create Dallas Plant with Finished Goods subinventory")

        dep_engine = DependencyEngine(setup_kb)
        missing = dep_engine.validate_dependencies(resolved)
        assert missing == []

        plan_gen = PlanGenerator(mock_client, setup_kb)
        plan = plan_gen.generate_simple_plan("Create org + subinventory", resolved)

        assert plan.dry_run is True
        ids = [s.task_id for s in plan.steps]
        assert ids.index("INV_ORG") < ids.index("INV_SUBINV")

        validator = SetupValidator(setup_kb)
        validation = validator.validate_plan(plan)
        assert validation.valid

    def test_pipeline_with_missing_deps(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        """Resolver returns a task that has missing prerequisites."""
        resolver_json = json.dumps({
            "tasks": [{
                "task_id": "INV_SUBINV",
                "task_name": "Create Subinventory",
                "module": "scm_inventory",
                "extracted_params": {
                    "SubinventoryCode": "FG",
                    "OrganizationCode": "DAL",
                    "SubinventoryDescription": "Finished Goods",
                },
                "reasoning": "Create subinventory",
            }],
            "dependency_chain": ["INV_SUBINV"],
            "confidence": 0.85,
            "reasoning": "Subinventory only",
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TaskResolver(mock_client, setup_kb)
        resolved = resolver.resolve("Create Finished Goods subinventory in DAL org")

        dep_engine = DependencyEngine(setup_kb)
        missing = dep_engine.validate_dependencies(resolved)
        assert "INV_ORG" in missing

    def test_cli_json_output_shape(self, mock_client: MagicMock, setup_kb: SetupKnowledgeBase) -> None:
        """Verify the output structure matches what __main__.py would produce."""
        resolver_json = json.dumps({
            "tasks": [{
                "task_id": "INV_UOM",
                "task_name": "Manage Units of Measure",
                "module": "scm_inventory",
                "extracted_params": {"UOMCode": "BX", "UnitOfMeasure": "Box"},
                "reasoning": "New UOM",
            }],
            "dependency_chain": ["INV_UOM"],
            "confidence": 0.88,
            "reasoning": "UOM setup",
        })
        mock_client.send_message.return_value = make_gateway_response(resolver_json)

        resolver = TaskResolver(mock_client, setup_kb)
        resolved = resolver.resolve("Add Box as a new UOM")

        plan_gen = PlanGenerator(mock_client, setup_kb)
        plan = plan_gen.generate_simple_plan("Add Box UOM", resolved)

        validator = SetupValidator(setup_kb)
        validation = validator.validate_plan(plan)

        output = {
            "plan": plan.model_dump(),
            "validation": validation.model_dump(),
        }
        # Verify it serializes to valid JSON
        serialized = json.dumps(output, indent=2)
        parsed = json.loads(serialized)
        assert "plan" in parsed
        assert "validation" in parsed
        assert parsed["plan"]["dry_run"] is True
