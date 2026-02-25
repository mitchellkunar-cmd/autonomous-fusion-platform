"""Tests for the test report generator."""

from __future__ import annotations

import json

import pytest

from test_agent.report_generator import ReportGenerator
from test_agent.schemas import TestReport, TestResult, TestStatus, TestType


def _make_report(**overrides) -> TestReport:
    defaults = dict(
        report_name="Test Report",
        source_type=TestType.SETUP_CONFIG,
        total_tests=3,
        passed=2,
        failed=1,
        warnings=0,
        errors=0,
        skipped=0,
        results=[
            TestResult(
                test_id="T1", test_name="Test 1", status=TestStatus.PASSED,
                expected={"Name": "DAL"}, actual={"Name": "DAL"},
                endpoint_queried="/test", message="OK", duration_ms=50,
            ),
            TestResult(
                test_id="T2", test_name="Test 2", status=TestStatus.PASSED,
                endpoint_queried="/test", message="OK", duration_ms=30,
            ),
            TestResult(
                test_id="T3", test_name="Test 3", status=TestStatus.FAILED,
                expected={"Name": "DAL"}, actual={"Name": "HOU"},
                endpoint_queried="/test", message="Name: expected 'DAL', got 'HOU'",
                duration_ms=45,
            ),
        ],
    )
    defaults.update(overrides)
    return TestReport(**defaults)


class TestReportGenerator:

    def test_to_json_valid(self) -> None:
        report = _make_report()
        gen = ReportGenerator()
        json_str = gen.to_json(report)
        parsed = json.loads(json_str)
        assert parsed["total_tests"] == 3
        assert parsed["passed"] == 2
        assert parsed["failed"] == 1
        assert len(parsed["results"]) == 3

    def test_to_json_roundtrip(self) -> None:
        report = _make_report()
        gen = ReportGenerator()
        json_str = gen.to_json(report)
        parsed = json.loads(json_str)
        restored = TestReport.model_validate(parsed)
        assert restored.total_tests == report.total_tests
        assert restored.passed == report.passed

    def test_to_summary_contains_counts(self) -> None:
        report = _make_report()
        gen = ReportGenerator()
        summary = gen.to_summary(report)
        assert "Total: 3" in summary
        assert "Passed: 2" in summary
        assert "Failed: 1" in summary

    def test_to_summary_shows_failures(self) -> None:
        report = _make_report()
        gen = ReportGenerator()
        summary = gen.to_summary(report)
        assert "FAILURES:" in summary
        assert "Test 3" in summary
        assert "DAL" in summary
        assert "HOU" in summary

    def test_to_summary_all_passed(self) -> None:
        report = _make_report(
            failed=0, passed=3,
            results=[
                TestResult(test_id="T1", test_name="Test 1", status=TestStatus.PASSED),
                TestResult(test_id="T2", test_name="Test 2", status=TestStatus.PASSED),
                TestResult(test_id="T3", test_name="Test 3", status=TestStatus.PASSED),
            ],
        )
        gen = ReportGenerator()
        summary = gen.to_summary(report)
        assert "ALL TESTS PASSED" in summary

    def test_to_summary_with_errors(self) -> None:
        report = _make_report(
            errors=1, failed=0, passed=2,
            results=[
                TestResult(test_id="T1", test_name="Test 1", status=TestStatus.PASSED),
                TestResult(test_id="T2", test_name="Test 2", status=TestStatus.PASSED),
                TestResult(test_id="T3", test_name="Test 3", status=TestStatus.ERROR,
                           message="Connection refused"),
            ],
        )
        gen = ReportGenerator()
        summary = gen.to_summary(report)
        assert "ISSUE(S) FOUND" in summary

    def test_to_json_includes_timestamp(self) -> None:
        report = _make_report()
        gen = ReportGenerator()
        parsed = json.loads(gen.to_json(report))
        assert "timestamp" in parsed
        assert parsed["timestamp"].endswith("Z")

    def test_to_summary_shows_connection(self) -> None:
        report = _make_report(connection="prod-us")
        gen = ReportGenerator()
        summary = gen.to_summary(report)
        assert "prod-us" in summary
