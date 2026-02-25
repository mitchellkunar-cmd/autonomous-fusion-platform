"""Tests for the test executor."""

from __future__ import annotations

from unittest.mock import MagicMock

import httpx
import pytest

from test_agent.fusion_client import FusionClient
from test_agent.schemas import (
    TestCase,
    TestPlan,
    TestPlanStep,
    TestResult,
    TestStatus,
    TestType,
)
from test_agent.test_executor import TestExecutor


@pytest.fixture
def mock_fusion_client() -> MagicMock:
    return MagicMock(spec=FusionClient)


def _make_test_case(test_id: str = "TEST_1", **overrides) -> TestCase:
    defaults = dict(
        test_id=test_id,
        test_name=f"Test {test_id}",
        test_type=TestType.SETUP_CONFIG,
        description="Test",
        endpoint="/fscmRestApi/resources/11.13.18.05/test",
        expected_values={"Name": "Dallas"},
        pass_criteria="Value matches",
    )
    defaults.update(overrides)
    return TestCase(**defaults)


def _make_plan(test_cases: list[TestCase]) -> TestPlan:
    steps = [
        TestPlanStep(step_number=i + 1, test_case=tc, rationale="test")
        for i, tc in enumerate(test_cases)
    ]
    return TestPlan(
        plan_name="Test Plan",
        description="Test",
        source_type=TestType.SETUP_CONFIG,
        steps=steps,
        total_tests=len(steps),
    )


class TestTestExecutor:

    def test_execute_passing_test(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.execute_test.return_value = {
            "items": [{"Name": "Dallas"}],
            "count": 1,
        }
        executor = TestExecutor(mock_fusion_client)
        tc = _make_test_case(expected_values={"Name": "Dallas"})
        result = executor.execute_test(tc)
        assert result.status == TestStatus.PASSED

    def test_execute_failing_test(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.execute_test.return_value = {
            "items": [{"Name": "Houston"}],
            "count": 1,
        }
        executor = TestExecutor(mock_fusion_client)
        tc = _make_test_case(expected_values={"Name": "Dallas"})
        result = executor.execute_test(tc)
        assert result.status == TestStatus.FAILED
        assert "Dallas" in result.message
        assert "Houston" in result.message

    def test_execute_count_check_pass(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.execute_test.return_value = {
            "items": [{}, {}, {}],
            "count": 3,
        }
        executor = TestExecutor(mock_fusion_client)
        tc = _make_test_case(expected_values={"count": 3})
        result = executor.execute_test(tc)
        assert result.status == TestStatus.PASSED

    def test_execute_count_check_fail(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.execute_test.return_value = {
            "items": [{}],
            "count": 1,
        }
        executor = TestExecutor(mock_fusion_client)
        tc = _make_test_case(expected_values={"count": 5})
        result = executor.execute_test(tc)
        assert result.status == TestStatus.FAILED

    def test_execute_http_error(self, mock_fusion_client: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.text = "Not Found"
        mock_fusion_client.execute_test.side_effect = httpx.HTTPStatusError(
            "Not Found", request=MagicMock(), response=mock_response,
        )
        executor = TestExecutor(mock_fusion_client)
        tc = _make_test_case()
        result = executor.execute_test(tc)
        assert result.status == TestStatus.ERROR
        assert "404" in result.message

    def test_execute_generic_error(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.execute_test.side_effect = ConnectionError("Network down")
        executor = TestExecutor(mock_fusion_client)
        tc = _make_test_case()
        result = executor.execute_test(tc)
        assert result.status == TestStatus.ERROR
        assert "Network down" in result.message

    def test_execute_plan(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.execute_test.return_value = {
            "items": [{"Name": "Dallas"}], "count": 1,
        }
        executor = TestExecutor(mock_fusion_client)
        plan = _make_plan([
            _make_test_case("T1", expected_values={"Name": "Dallas"}),
            _make_test_case("T2", expected_values={"Name": "Dallas"}),
        ])
        report = executor.execute_plan(plan, connection_name="test-env")
        assert report.total_tests == 2
        assert report.passed == 2
        assert report.failed == 0
        assert report.connection == "test-env"

    def test_skips_unmet_dependencies(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.execute_test.return_value = {"items": [{"Name": "Wrong"}], "count": 1}

        executor = TestExecutor(mock_fusion_client)
        plan = _make_plan([
            _make_test_case("T1", expected_values={"Name": "Dallas"}),  # will fail
            _make_test_case("T2", expected_values={"Name": "X"}, dependencies=["T1"]),  # should skip
        ])
        report = executor.execute_plan(plan)
        assert report.skipped == 1
        skip_result = next(r for r in report.results if r.test_id == "T2")
        assert skip_result.status == TestStatus.SKIPPED

    def test_report_summary(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.execute_test.return_value = {"items": [{"Name": "X"}], "count": 1}
        executor = TestExecutor(mock_fusion_client)
        plan = _make_plan([_make_test_case("T1", expected_values={"Name": "X"})])
        report = executor.execute_plan(plan)
        assert "1/1 tests passed" in report.summary

    def test_top_level_field_check(self, mock_fusion_client: MagicMock) -> None:
        """Test that top-level fields (like ESS Phase) are checked."""
        mock_fusion_client.execute_test.return_value = {
            "Phase": "COMPLETED",
            "Status": "SUCCEEDED",
        }
        executor = TestExecutor(mock_fusion_client)
        tc = _make_test_case(expected_values={"Phase": "COMPLETED", "Status": "SUCCEEDED"})
        result = executor.execute_test(tc)
        assert result.status == TestStatus.PASSED
