"""Tests for the test generator (FBDI, setup, payload validation test generation)."""

from __future__ import annotations

import pytest

from test_agent.schemas import TestType
from test_agent.test_generator import TestGenerator


@pytest.fixture
def generator() -> TestGenerator:
    return TestGenerator()


class TestFbdiTestGeneration:

    def test_generates_ess_test(self, generator: TestGenerator) -> None:
        plan = generator.generate_fbdi_tests(
            template_id="INV_TRANSACTION",
            sheet_data={"InvTransactionsInterface": [{"TransactionNumber": "T001"}]},
            record_count=1,
            ess_request_id=12345,
        )
        ids = [s.test_case.test_id for s in plan.steps]
        assert "FBDI_INV_TRANSACTION_ESS_COMPLETE" in ids

    def test_generates_record_count_test(self, generator: TestGenerator) -> None:
        plan = generator.generate_fbdi_tests(
            template_id="INV_TRANSACTION",
            sheet_data={},
            record_count=50,
        )
        ids = [s.test_case.test_id for s in plan.steps]
        assert "FBDI_INV_TRANSACTION_RECORD_COUNT" in ids
        count_test = next(s for s in plan.steps if "RECORD_COUNT" in s.test_case.test_id)
        assert count_test.test_case.expected_values["count"] == 50

    def test_generates_key_field_tests(self, generator: TestGenerator) -> None:
        plan = generator.generate_fbdi_tests(
            template_id="INV_TRANSACTION",
            sheet_data={"Sheet1": [
                {"TransactionNumber": "T001", "Amount": "100"},
                {"TransactionNumber": "T002", "Amount": "200"},
            ]},
            record_count=2,
            key_fields={"Sheet1": ["TransactionNumber"]},
        )
        ids = [s.test_case.test_id for s in plan.steps]
        assert any("ROW_0" in tid for tid in ids)
        assert any("ROW_1" in tid for tid in ids)

    def test_generates_error_report_test(self, generator: TestGenerator) -> None:
        plan = generator.generate_fbdi_tests(
            template_id="AP_INVOICE",
            sheet_data={},
            record_count=10,
            ess_request_id=99999,
        )
        ids = [s.test_case.test_id for s in plan.steps]
        assert "FBDI_AP_INVOICE_NO_ERRORS" in ids

    def test_plan_type_is_fbdi(self, generator: TestGenerator) -> None:
        plan = generator.generate_fbdi_tests(
            template_id="GL_JOURNAL",
            sheet_data={},
            record_count=5,
        )
        assert plan.source_type == TestType.FBDI_IMPORT

    def test_no_ess_tests_without_request_id(self, generator: TestGenerator) -> None:
        plan = generator.generate_fbdi_tests(
            template_id="INV_TRANSACTION",
            sheet_data={},
            record_count=5,
        )
        ids = [s.test_case.test_id for s in plan.steps]
        assert not any("ESS" in tid for tid in ids)

    def test_limits_key_field_rows(self, generator: TestGenerator) -> None:
        rows = [{"Code": f"C{i}"} for i in range(20)]
        plan = generator.generate_fbdi_tests(
            template_id="INV_TRANSACTION",
            sheet_data={"Sheet1": rows},
            record_count=20,
            key_fields={"Sheet1": ["Code"]},
        )
        row_tests = [s for s in plan.steps if "ROW_" in s.test_case.test_id]
        assert len(row_tests) <= 5  # capped at 5 rows


class TestSetupTestGeneration:

    def test_generates_exists_tests(self, generator: TestGenerator) -> None:
        plan_data = {
            "plan_name": "Test Plan",
            "description": "Test",
            "steps": [
                {
                    "task_id": "INV_ORG",
                    "task_name": "Create Inventory Organization",
                    "rest_payload": {
                        "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
                        "payload": {"OrganizationCode": "DAL", "OrganizationName": "Dallas"},
                    },
                },
            ],
            "estimated_modules": ["scm_inventory"],
        }
        plan = generator.generate_setup_tests(plan_data)
        assert plan.total_tests >= 1
        assert plan.steps[0].test_case.test_id == "SETUP_INV_ORG_EXISTS"

    def test_extracts_expected_values(self, generator: TestGenerator) -> None:
        plan_data = {
            "steps": [{
                "task_id": "INV_ORG",
                "task_name": "Create Org",
                "rest_payload": {
                    "endpoint": "/test",
                    "payload": {"OrganizationCode": "DAL", "OrganizationName": "Dallas"},
                },
            }],
        }
        plan = generator.generate_setup_tests(plan_data)
        expected = plan.steps[0].test_case.expected_values
        assert expected["OrganizationCode"] == "DAL"
        assert expected["OrganizationName"] == "Dallas"

    def test_skips_placeholder_values(self, generator: TestGenerator) -> None:
        plan_data = {
            "steps": [{
                "task_id": "INV_SUBINV",
                "task_name": "Create Sub",
                "rest_payload": {
                    "endpoint": "/test",
                    "payload": {"OrgId": "{{step_1_OrganizationId}}", "Code": "FG"},
                },
            }],
        }
        plan = generator.generate_setup_tests(plan_data)
        expected = plan.steps[0].test_case.expected_values
        assert "OrgId" not in expected
        assert expected["Code"] == "FG"

    def test_multi_step_plan(self, generator: TestGenerator) -> None:
        plan_data = {
            "steps": [
                {"task_id": "INV_ORG", "task_name": "Create Org",
                 "rest_payload": {"endpoint": "/orgs", "payload": {"Code": "DAL"}}},
                {"task_id": "INV_SUBINV", "task_name": "Create Sub",
                 "rest_payload": {"endpoint": "/subs", "payload": {"Code": "FG"}}},
            ],
        }
        plan = generator.generate_setup_tests(plan_data)
        assert plan.total_tests == 2


class TestPayloadTestGeneration:

    def test_generates_config_test(self, generator: TestGenerator) -> None:
        payload = {
            "task_id": "INV_ORG",
            "task_name": "Create Inventory Organization",
            "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
            "payload": {"OrganizationCode": "DAL"},
        }
        tc = generator.generate_payload_test(payload)
        assert tc.test_id == "CONFIG_INV_ORG_VERIFY"
        assert tc.test_type == TestType.SETUP_CONFIG
        assert tc.expected_values["OrganizationCode"] == "DAL"
