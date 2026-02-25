"""Tests for the setup configuration validator."""

from __future__ import annotations

import pytest

from setup_agent.schemas import (
    ImplementationPlan,
    PlanStep,
    RestPayload,
    ValidationResult,
)
from setup_agent.setup_knowledge_base import SetupKnowledgeBase
from setup_agent.validator import SetupValidator


@pytest.fixture
def setup_kb() -> SetupKnowledgeBase:
    return SetupKnowledgeBase()


@pytest.fixture
def validator(setup_kb: SetupKnowledgeBase) -> SetupValidator:
    return SetupValidator(setup_kb)


def _make_payload(task_id: str, payload: dict, **overrides) -> RestPayload:
    return RestPayload(
        task_id=task_id,
        task_name=overrides.get("task_name", task_id),
        http_method=overrides.get("http_method", "POST"),
        endpoint=overrides.get("endpoint", "/fscmRestApi/resources/11.13.18.05/test"),
        payload=payload,
        description=overrides.get("description", "test"),
    )


def _make_plan(steps: list[PlanStep]) -> ImplementationPlan:
    return ImplementationPlan(
        plan_name="Test Plan",
        description="Test",
        steps=steps,
        total_api_calls=len(steps),
        estimated_modules=["scm_inventory"],
        dry_run=True,
    )


def _make_step(step_number: int, task_id: str, payload: dict, **overrides) -> PlanStep:
    return PlanStep(
        step_number=step_number,
        task_id=task_id,
        task_name=overrides.get("task_name", task_id),
        description=overrides.get("description", "test"),
        rest_payload=_make_payload(task_id, payload),
        expected_result="ok",
        rollback_approach="delete",
        dependencies_met=True,
    )


class TestValidatePayload:

    def test_valid_payload(self, validator: SetupValidator) -> None:
        payload = _make_payload("INV_ORG", {
            "OrganizationCode": "DAL",
            "OrganizationName": "Dallas Plant",
            "ManagementBusinessUnitName": "US Manufacturing",
            "LegalEntityName": "US Legal Entity",
        })
        result = validator.validate_payload(payload)
        assert result.valid

    def test_missing_required_param(self, validator: SetupValidator) -> None:
        payload = _make_payload("INV_ORG", {
            "OrganizationCode": "DAL",
            # Missing OrganizationName and ManagementBusinessUnitName
        })
        result = validator.validate_payload(payload)
        assert not result.valid
        assert any("Missing required" in e for e in result.errors)

    def test_unknown_task(self, validator: SetupValidator) -> None:
        payload = _make_payload("NONEXISTENT", {"foo": "bar"})
        result = validator.validate_payload(payload)
        assert not result.valid
        assert any("not found" in e for e in result.errors)

    def test_unknown_param_warns(self, validator: SetupValidator) -> None:
        payload = _make_payload("INV_ORG", {
            "OrganizationCode": "DAL",
            "OrganizationName": "Dallas",
            "ManagementBusinessUnitName": "US",
            "CompletelyMadeUp": "value",
        })
        result = validator.validate_payload(payload)
        assert any("Unknown parameter" in w for w in result.warnings)

    def test_max_length_violation(self, validator: SetupValidator, setup_kb: SetupKnowledgeBase) -> None:
        # OrganizationCode has max_length 18
        payload = _make_payload("INV_ORG", {
            "OrganizationCode": "A" * 25,
            "OrganizationName": "Dallas",
            "ManagementBusinessUnitName": "US",
        })
        result = validator.validate_payload(payload)
        assert len(result.invalid_params) > 0
        assert any("max" in p.lower() for p in result.invalid_params)

    def test_valid_values_violation(self, validator: SetupValidator, setup_kb: SetupKnowledgeBase) -> None:
        # Find a task with valid_values to test
        for task in setup_kb.get_all_tasks():
            if task.valid_values:
                field = next(iter(task.valid_values))
                payload = _make_payload(task.task_id, {field: "INVALID_VALUE_XYZ"})
                result = validator.validate_payload(payload)
                assert len(result.constraint_violations) > 0
                break


class TestValidatePlan:

    def test_valid_plan(self, validator: SetupValidator) -> None:
        plan = _make_plan([
            _make_step(1, "INV_ORG", {
                "OrganizationCode": "DAL",
                "OrganizationName": "Dallas",
                "ManagementBusinessUnitName": "US",
                "LegalEntityName": "US Legal Entity",
            }),
            _make_step(2, "INV_SUBINV", {
                "SubinventoryCode": "FG",
                "SubinventoryDescription": "Finished Goods",
            }),
        ])
        result = validator.validate_plan(plan)
        assert result.valid

    def test_dependency_ordering_error(self, validator: SetupValidator) -> None:
        # INV_SUBINV depends on INV_ORG, but we put SUBINV first
        plan = _make_plan([
            _make_step(1, "INV_SUBINV", {
                "SubinventoryCode": "FG",
                "OrganizationCode": "DAL",
                "SubinventoryDescription": "Finished Goods",
            }),
            _make_step(2, "INV_ORG", {
                "OrganizationCode": "DAL",
                "OrganizationName": "Dallas",
                "ManagementBusinessUnitName": "US",
            }),
        ])
        result = validator.validate_plan(plan)
        assert not result.valid
        assert any("later" in e for e in result.errors)

    def test_missing_dependency_warns(self, validator: SetupValidator) -> None:
        # INV_SUBINV depends on INV_ORG, which isn't in the plan
        plan = _make_plan([
            _make_step(1, "INV_SUBINV", {
                "SubinventoryCode": "FG",
                "OrganizationCode": "DAL",
                "SubinventoryDescription": "Finished Goods",
            }),
        ])
        result = validator.validate_plan(plan)
        assert "INV_ORG" in result.missing_dependencies
        assert any("assumed already configured" in w for w in result.warnings)

    def test_empty_plan(self, validator: SetupValidator) -> None:
        plan = _make_plan([])
        result = validator.validate_plan(plan)
        assert result.valid

    def test_cross_module_dependency(self, validator: SetupValidator) -> None:
        # CST_ORG depends on FIN_LEDGER
        plan = _make_plan([
            _make_step(1, "CST_ORG", {"CostOrganizationCode": "DAL", "LedgerName": "US Ledger"}),
        ])
        result = validator.validate_plan(plan)
        assert "FIN_LEDGER" in result.missing_dependencies
