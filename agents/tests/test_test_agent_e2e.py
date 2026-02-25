"""End-to-end tests for the test agent pipeline."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from test_agent.comparison_engine import ComparisonEngine
from test_agent.fusion_client import FusionClient
from test_agent.regression_builder import RegressionBuilder
from test_agent.report_generator import ReportGenerator
from test_agent.schemas import TestStatus, TestType
from test_agent.test_executor import TestExecutor
from test_agent.test_generator import TestGenerator


@pytest.fixture
def mock_fusion_client() -> MagicMock:
    return MagicMock(spec=FusionClient)


@pytest.fixture
def temp_regression_kb(tmp_path: Path) -> RegressionBuilder:
    src = Path(__file__).parent.parent / "knowledge_base" / "tests"
    dst = tmp_path / "tests"
    shutil.copytree(src, dst)
    return RegressionBuilder(kb_dir=dst)


class TestE2ESetupValidation:

    def test_full_pipeline_setup(self, mock_fusion_client: MagicMock, temp_regression_kb: RegressionBuilder) -> None:
        """Generate tests from a setup plan, execute them, save as regression."""
        # Step 1: Generate tests from setup plan
        plan_data = {
            "plan_name": "Dallas Plant Setup",
            "description": "Create inventory org and subinventory",
            "steps": [
                {
                    "task_id": "INV_ORG",
                    "task_name": "Create Inventory Organization",
                    "rest_payload": {
                        "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
                        "payload": {"OrganizationCode": "DAL", "OrganizationName": "Dallas Plant"},
                    },
                },
                {
                    "task_id": "INV_SUBINV",
                    "task_name": "Create Subinventory",
                    "rest_payload": {
                        "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations/1/child/Subinventories",
                        "payload": {"SubinventoryCode": "FG"},
                    },
                },
            ],
            "estimated_modules": ["scm_inventory"],
        }

        generator = TestGenerator()
        test_plan = generator.generate_setup_tests(plan_data)
        assert test_plan.total_tests == 2

        # Step 2: Execute tests (mock all responses as passing)
        mock_fusion_client.execute_test.return_value = {
            "items": [{"OrganizationCode": "DAL", "OrganizationName": "Dallas Plant", "SubinventoryCode": "FG"}],
            "count": 1,
        }

        executor = TestExecutor(mock_fusion_client)
        report = executor.execute_plan(test_plan, connection_name="sandbox-01")
        assert report.passed == 2
        assert report.failed == 0

        # Step 3: Save as regression suite
        suite_id = temp_regression_kb.save_from_plan(
            test_plan, report, module="scm_inventory", suite_id="dallas-plant-regression",
        )
        suite = temp_regression_kb.load_suite(suite_id)
        assert len(suite.tests) == 2

        # Step 4: Convert back to executable plan
        reg_plan = temp_regression_kb.suite_to_plan(suite_id)
        assert reg_plan.source_type == TestType.REGRESSION
        assert reg_plan.total_tests == 2

    def test_full_pipeline_with_failures(self, mock_fusion_client: MagicMock) -> None:
        """Test pipeline where some validations fail."""
        generator = TestGenerator()
        plan_data = {
            "steps": [
                {
                    "task_id": "INV_ORG",
                    "task_name": "Create Org",
                    "rest_payload": {
                        "endpoint": "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations",
                        "payload": {"OrganizationCode": "DAL"},
                    },
                },
            ],
        }
        test_plan = generator.generate_setup_tests(plan_data)

        # Return wrong value
        mock_fusion_client.execute_test.return_value = {
            "items": [{"OrganizationCode": "HOU"}],  # Wrong!
            "count": 1,
        }

        executor = TestExecutor(mock_fusion_client)
        report = executor.execute_plan(test_plan)
        assert report.failed == 1
        assert "DAL" in report.results[0].message
        assert "HOU" in report.results[0].message


class TestE2EFbdiValidation:

    def test_fbdi_validation_pipeline(self, mock_fusion_client: MagicMock) -> None:
        generator = TestGenerator()
        plan = generator.generate_fbdi_tests(
            template_id="INV_TRANSACTION",
            sheet_data={"Sheet1": [
                {"TransactionNumber": "T001", "Amount": "100"},
            ]},
            record_count=1,
            key_fields={"Sheet1": ["TransactionNumber"]},
            ess_request_id=12345,
        )
        assert plan.total_tests >= 3  # ESS + count + key fields + error report

        mock_fusion_client.execute_test.return_value = {
            "items": [{"TransactionNumber": "T001", "Amount": "100"}],
            "count": 1,
            "Phase": "COMPLETED",
            "Status": "SUCCEEDED",
        }

        executor = TestExecutor(mock_fusion_client)
        report = executor.execute_plan(plan, connection_name="test-env")

        # Check report can be serialized
        reporter = ReportGenerator()
        json_output = reporter.to_json(report)
        parsed = json.loads(json_output)
        assert "results" in parsed


class TestE2EComparison:

    def test_before_after_comparison(self, mock_fusion_client: MagicMock) -> None:
        engine = ComparisonEngine(mock_fusion_client)
        ep = "/fscmRestApi/resources/11.13.18.05/inventoryOrganizations"

        # Before: 2 orgs
        mock_fusion_client.get_items.return_value = [
            {"Id": 1, "Name": "Org1"},
            {"Id": 2, "Name": "Org2"},
        ]
        before = engine.take_snapshot([ep], description="Before adding org")

        # After: 3 orgs
        mock_fusion_client.get_items.return_value = [
            {"Id": 1, "Name": "Org1"},
            {"Id": 2, "Name": "Org2"},
            {"Id": 3, "Name": "Org3"},
        ]
        after = engine.take_snapshot([ep], description="After adding org")

        result = engine.compare(before, after)
        assert result.added_records[ep] == 1
        assert result.changes_detected == 1
        assert result.side_effects == []


class TestE2EReportOutput:

    def test_json_output_shape(self, mock_fusion_client: MagicMock) -> None:
        generator = TestGenerator()
        plan = generator.generate_fbdi_tests(
            template_id="AP_INVOICE",
            sheet_data={},
            record_count=10,
        )

        mock_fusion_client.execute_test.return_value = {"items": [], "count": 10}
        executor = TestExecutor(mock_fusion_client)
        report = executor.execute_plan(plan)

        # Full output structure matching __main__.py
        output = {
            "test_plan": plan.model_dump(),
            "report": report.model_dump(),
        }
        serialized = json.dumps(output, indent=2)
        parsed = json.loads(serialized)
        assert "test_plan" in parsed
        assert "report" in parsed
        assert parsed["report"]["source_type"] == "FBDI_IMPORT"
