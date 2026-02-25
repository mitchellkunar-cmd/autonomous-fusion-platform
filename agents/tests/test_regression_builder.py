"""Tests for the regression test builder."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from test_agent.regression_builder import RegressionBuilder
from test_agent.schemas import (
    RegressionTest,
    TestCase,
    TestPlan,
    TestPlanStep,
    TestReport,
    TestResult,
    TestStatus,
    TestType,
)


@pytest.fixture
def temp_kb(tmp_path: Path) -> RegressionBuilder:
    """Copy real KB test files to temp dir for safe mutation."""
    src = Path(__file__).parent.parent / "knowledge_base" / "tests"
    dst = tmp_path / "tests"
    shutil.copytree(src, dst)
    return RegressionBuilder(kb_dir=dst)


@pytest.fixture
def empty_kb(tmp_path: Path) -> RegressionBuilder:
    """Empty KB dir for testing creation from scratch."""
    dst = tmp_path / "tests"
    dst.mkdir(parents=True)
    return RegressionBuilder(kb_dir=dst)


def _make_plan_and_report() -> tuple[TestPlan, TestReport]:
    tc1 = TestCase(
        test_id="TEST_1", test_name="Test 1", test_type=TestType.SETUP_CONFIG,
        description="Test 1", endpoint="/test1", pass_criteria="pass",
        expected_values={"Code": "DAL"},
    )
    tc2 = TestCase(
        test_id="TEST_2", test_name="Test 2", test_type=TestType.SETUP_CONFIG,
        description="Test 2", endpoint="/test2", pass_criteria="pass",
        expected_values={"Code": "FG"},
    )
    plan = TestPlan(
        plan_name="Test Plan",
        description="Test",
        source_type=TestType.SETUP_CONFIG,
        steps=[
            TestPlanStep(step_number=1, test_case=tc1, rationale="r1"),
            TestPlanStep(step_number=2, test_case=tc2, rationale="r2"),
        ],
        total_tests=2,
    )
    report = TestReport(
        report_name="Test Report",
        source_type=TestType.SETUP_CONFIG,
        total_tests=2, passed=2, failed=0,
        results=[
            TestResult(test_id="TEST_1", test_name="Test 1", status=TestStatus.PASSED),
            TestResult(test_id="TEST_2", test_name="Test 2", status=TestStatus.PASSED),
        ],
    )
    return plan, report


class TestRegressionBuilder:

    def test_load_index(self, temp_kb: RegressionBuilder) -> None:
        idx = temp_kb.load_index()
        assert idx.version == "1.0"
        assert len(idx.suites) >= 2

    def test_load_suite(self, temp_kb: RegressionBuilder) -> None:
        suite = temp_kb.load_suite("scm-inventory-baseline")
        assert suite.suite_id == "scm-inventory-baseline"
        assert len(suite.tests) == 5

    def test_load_unknown_suite_raises(self, temp_kb: RegressionBuilder) -> None:
        with pytest.raises(KeyError):
            temp_kb.load_suite("nonexistent")

    def test_list_suites(self, temp_kb: RegressionBuilder) -> None:
        suites = temp_kb.list_suites()
        assert "scm-inventory-baseline" in suites
        assert "erp-financials-baseline" in suites

    def test_save_from_plan(self, temp_kb: RegressionBuilder) -> None:
        plan, report = _make_plan_and_report()
        suite_id = temp_kb.save_from_plan(plan, report, module="scm_inventory", suite_id="test-save")

        assert suite_id == "test-save"
        suite = temp_kb.load_suite("test-save")
        assert len(suite.tests) == 2
        assert suite.tests[0].test_id == "TEST_1"

    def test_save_only_passing_tests(self, temp_kb: RegressionBuilder) -> None:
        plan, report = _make_plan_and_report()
        # Make test 2 fail
        report.results[1] = TestResult(
            test_id="TEST_2", test_name="Test 2", status=TestStatus.FAILED,
        )
        suite_id = temp_kb.save_from_plan(plan, report, module="scm_inventory", suite_id="partial")

        suite = temp_kb.load_suite("partial")
        assert len(suite.tests) == 1
        assert suite.tests[0].test_id == "TEST_1"

    def test_save_test_to_existing_suite(self, temp_kb: RegressionBuilder) -> None:
        new_test = RegressionTest(
            test_id="NEW_TEST",
            test_name="New Test",
            module="scm_inventory",
            test_type=TestType.REGRESSION,
            description="New regression test",
            endpoint="/test/new",
            pass_criteria="passes",
        )
        added = temp_kb.save_test(new_test, "scm-inventory-baseline")
        assert added is True

        suite = temp_kb.load_suite("scm-inventory-baseline")
        ids = [t.test_id for t in suite.tests]
        assert "NEW_TEST" in ids

    def test_save_duplicate_test_rejected(self, temp_kb: RegressionBuilder) -> None:
        # Get an existing test ID
        suite = temp_kb.load_suite("scm-inventory-baseline")
        existing_id = suite.tests[0].test_id

        dupe = RegressionTest(
            test_id=existing_id,
            test_name="Duplicate",
            module="scm_inventory",
            test_type=TestType.REGRESSION,
            description="Dupe",
            endpoint="/test",
            pass_criteria="passes",
        )
        added = temp_kb.save_test(dupe, "scm-inventory-baseline")
        assert added is False

    def test_suite_to_plan(self, temp_kb: RegressionBuilder) -> None:
        plan = temp_kb.suite_to_plan("scm-inventory-baseline")
        assert plan.source_type == TestType.REGRESSION
        assert plan.total_tests == 5
        assert len(plan.steps) == 5

    def test_suite_to_plan_test_cases_valid(self, temp_kb: RegressionBuilder) -> None:
        plan = temp_kb.suite_to_plan("scm-inventory-baseline")
        for step in plan.steps:
            tc = step.test_case
            assert tc.test_id
            assert tc.endpoint.startswith("/fscmRestApi/")

    def test_create_suite_from_scratch(self, empty_kb: RegressionBuilder) -> None:
        plan, report = _make_plan_and_report()
        suite_id = empty_kb.save_from_plan(plan, report, module="test_module", suite_id="new-suite")

        suite = empty_kb.load_suite("new-suite")
        assert len(suite.tests) == 2

    def test_index_updated_after_save(self, temp_kb: RegressionBuilder) -> None:
        plan, report = _make_plan_and_report()
        temp_kb.save_from_plan(plan, report, module="scm_inventory", suite_id="new-save")

        suites = temp_kb.list_suites()
        assert "new-save" in suites
        assert suites["new-save"].test_count == 2
