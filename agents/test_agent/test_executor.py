"""Execute validation tests against Oracle Fusion REST APIs."""

from __future__ import annotations

import time

import httpx

from test_agent.fusion_client import FusionClient
from test_agent.schemas import (
    TestCase,
    TestPlan,
    TestReport,
    TestResult,
    TestStatus,
    TestType,
)


class TestExecutor:
    """Executes test plans using read-only GET calls via FusionClient."""

    def __init__(self, client: FusionClient) -> None:
        self._client = client

    def execute_plan(self, plan: TestPlan, connection_name: str = "") -> TestReport:
        """Execute all tests in a plan and produce a report."""
        results: list[TestResult] = []
        passed_ids: set[str] = set()
        failed_ids: set[str] = set()

        for step in plan.steps:
            tc = step.test_case

            # Check if dependencies are satisfied
            if tc.dependencies:
                unmet = [d for d in tc.dependencies if d not in passed_ids]
                if unmet:
                    result = TestResult(
                        test_id=tc.test_id,
                        test_name=tc.test_name,
                        status=TestStatus.SKIPPED,
                        endpoint_queried=tc.endpoint,
                        message=f"Skipped: dependencies not met ({', '.join(unmet)})",
                    )
                    results.append(result)
                    continue

            result = self.execute_test(tc)
            results.append(result)

            if result.status == TestStatus.PASSED:
                passed_ids.add(tc.test_id)
            else:
                failed_ids.add(tc.test_id)

        return _build_report(plan, results, connection_name)

    def execute_test(self, test_case: TestCase) -> TestResult:
        """Execute a single test case and return the result."""
        start = time.monotonic()
        try:
            data = self._client.execute_test(
                endpoint=test_case.endpoint,
                method=test_case.http_method,
                params=test_case.query_params or None,
            )
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return _evaluate_result(test_case, data, elapsed_ms)
        except httpx.HTTPStatusError as e:
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return TestResult(
                test_id=test_case.test_id,
                test_name=test_case.test_name,
                status=TestStatus.ERROR,
                endpoint_queried=test_case.endpoint,
                message=f"HTTP {e.response.status_code}: {e.response.text[:200]}",
                duration_ms=elapsed_ms,
            )
        except Exception as e:
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return TestResult(
                test_id=test_case.test_id,
                test_name=test_case.test_name,
                status=TestStatus.ERROR,
                endpoint_queried=test_case.endpoint,
                message=str(e),
                duration_ms=elapsed_ms,
            )


def _evaluate_result(test_case: TestCase, response_data: dict, elapsed_ms: int) -> TestResult:
    """Compare response data against expected values."""
    actual: dict[str, str | int | float | bool | None] = {}
    mismatches: list[str] = []

    # For count checks
    if "count" in test_case.expected_values:
        actual_count = response_data.get("count", len(response_data.get("items", [])))
        actual["count"] = actual_count
        expected_count = test_case.expected_values["count"]
        if isinstance(expected_count, int) and actual_count < expected_count:
            mismatches.append(f"count: expected >= {expected_count}, got {actual_count}")

    # For field value checks — look in items array
    items = response_data.get("items", [])
    if items and test_case.expected_values:
        first_item = items[0]
        for key, expected_val in test_case.expected_values.items():
            if key == "count":
                continue
            if key in first_item:
                actual_val = first_item[key]
                actual[key] = actual_val
                if str(actual_val) != str(expected_val):
                    mismatches.append(f"{key}: expected '{expected_val}', got '{actual_val}'")
            elif key == "rows_failed":
                # Special case for error report
                continue

    # For top-level field checks (e.g., ESS job status)
    for key, expected_val in test_case.expected_values.items():
        if key in response_data and key not in actual:
            actual_val = response_data[key]
            actual[key] = actual_val
            if str(actual_val) != str(expected_val):
                mismatches.append(f"{key}: expected '{expected_val}', got '{actual_val}'")

    if mismatches:
        return TestResult(
            test_id=test_case.test_id,
            test_name=test_case.test_name,
            status=TestStatus.FAILED,
            expected=dict(test_case.expected_values),
            actual=actual,
            endpoint_queried=test_case.endpoint,
            message="; ".join(mismatches),
            duration_ms=elapsed_ms,
        )

    return TestResult(
        test_id=test_case.test_id,
        test_name=test_case.test_name,
        status=TestStatus.PASSED,
        expected=dict(test_case.expected_values),
        actual=actual,
        endpoint_queried=test_case.endpoint,
        message="All checks passed",
        duration_ms=elapsed_ms,
    )


def _build_report(plan: TestPlan, results: list[TestResult], connection_name: str) -> TestReport:
    """Build a test report from results."""
    passed = sum(1 for r in results if r.status == TestStatus.PASSED)
    failed = sum(1 for r in results if r.status == TestStatus.FAILED)
    warnings = sum(1 for r in results if r.status == TestStatus.WARNING)
    errors = sum(1 for r in results if r.status == TestStatus.ERROR)
    skipped = sum(1 for r in results if r.status == TestStatus.SKIPPED)

    summary_parts = [f"{passed}/{len(results)} tests passed"]
    if failed:
        summary_parts.append(f"{failed} failed")
    if errors:
        summary_parts.append(f"{errors} errors")
    if warnings:
        summary_parts.append(f"{warnings} warnings")
    if skipped:
        summary_parts.append(f"{skipped} skipped")

    return TestReport(
        report_name=plan.plan_name,
        connection=connection_name,
        source_type=plan.source_type,
        total_tests=len(results),
        passed=passed,
        failed=failed,
        warnings=warnings,
        errors=errors,
        skipped=skipped,
        results=results,
        summary=", ".join(summary_parts),
    )
