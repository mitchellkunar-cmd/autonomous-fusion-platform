"""Build and manage reusable regression test suites."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from filelock import FileLock

from test_agent.schemas import (
    RegressionSuiteData,
    RegressionSuiteEntry,
    RegressionSuiteIndex,
    RegressionTest,
    TestCase,
    TestPlan,
    TestReport,
    TestResult,
    TestStatus,
    TestType,
)


class RegressionBuilder:
    """Saves validated tests as reusable regression tests."""

    def __init__(self, kb_dir: Path | None = None) -> None:
        self._kb_dir = kb_dir or Path(__file__).parent.parent / "knowledge_base" / "tests"
        self._index: RegressionSuiteIndex | None = None

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load_index(self) -> RegressionSuiteIndex:
        if self._index is None:
            index_path = self._kb_dir / "index.json"
            if index_path.exists():
                with open(index_path) as f:
                    self._index = RegressionSuiteIndex.model_validate(json.load(f))
            else:
                self._index = RegressionSuiteIndex()
        return self._index

    def load_suite(self, suite_id: str) -> RegressionSuiteData:
        idx = self.load_index()
        if suite_id not in idx.suites:
            raise KeyError(f"Unknown regression suite: {suite_id}")
        file_path = self._kb_dir / idx.suites[suite_id].file
        with open(file_path) as f:
            return RegressionSuiteData.model_validate(json.load(f))

    def list_suites(self) -> dict[str, RegressionSuiteEntry]:
        return dict(self.load_index().suites)

    def reload(self) -> None:
        self._index = None

    # ------------------------------------------------------------------
    # Building regression tests from completed validations
    # ------------------------------------------------------------------

    def save_from_plan(
        self,
        plan: TestPlan,
        report: TestReport,
        module: str,
        suite_id: str | None = None,
    ) -> str:
        """Save passing tests from a validation run as a regression suite.

        Args:
            plan: The test plan that was executed.
            report: The test report from execution.
            module: Module name for organization (e.g., "scm_inventory").
            suite_id: Optional suite ID; auto-generated if not provided.

        Returns:
            The suite_id of the saved regression suite.
        """
        if suite_id is None:
            suite_id = _generate_suite_id(plan, module)

        # Only save tests that passed
        passed_ids = {r.test_id for r in report.results if r.status == TestStatus.PASSED}
        regression_tests: list[RegressionTest] = []

        for step in plan.steps:
            tc = step.test_case
            if tc.test_id not in passed_ids:
                continue
            regression_tests.append(RegressionTest(
                test_id=tc.test_id,
                test_name=tc.test_name,
                module=module,
                test_type=tc.test_type,
                description=tc.description,
                endpoint=tc.endpoint,
                http_method=tc.http_method,
                query_params=tc.query_params,
                expected_values=tc.expected_values,
                pass_criteria=tc.pass_criteria,
                created_from=plan.plan_name,
                tags=[module, plan.source_type.value],
            ))

        if not regression_tests:
            return suite_id

        suite = RegressionSuiteData(
            suite_id=suite_id,
            display_name=plan.plan_name,
            module=module,
            tests=regression_tests,
        )

        self._write_suite(suite)
        self._update_index(suite_id, suite)
        self.reload()
        return suite_id

    def save_test(self, test: RegressionTest, suite_id: str) -> bool:
        """Add a single regression test to an existing suite. Returns True if added."""
        try:
            suite = self.load_suite(suite_id)
        except KeyError:
            suite = RegressionSuiteData(
                suite_id=suite_id,
                display_name=suite_id,
                module=test.module,
                tests=[],
            )

        # Avoid duplicates
        if any(t.test_id == test.test_id for t in suite.tests):
            return False

        suite.tests.append(test)
        self._write_suite(suite)
        self._update_index(suite_id, suite)
        self.reload()
        return True

    def suite_to_plan(self, suite_id: str) -> TestPlan:
        """Convert a regression suite back into an executable test plan."""
        suite = self.load_suite(suite_id)
        steps: list = []
        for i, rt in enumerate(suite.tests):
            tc = TestCase(
                test_id=rt.test_id,
                test_name=rt.test_name,
                test_type=rt.test_type,
                description=rt.description,
                endpoint=rt.endpoint,
                http_method=rt.http_method,
                query_params=rt.query_params,
                expected_values=rt.expected_values,
                pass_criteria=rt.pass_criteria,
            )
            from test_agent.schemas import TestPlanStep
            steps.append(TestPlanStep(
                step_number=i + 1,
                test_case=tc,
                rationale=f"Regression test: {rt.created_from}",
            ))

        return TestPlan(
            plan_name=f"Regression: {suite.display_name}",
            description=f"Regression suite {suite_id} ({len(suite.tests)} tests)",
            source_type=TestType.REGRESSION,
            steps=steps,
            total_tests=len(steps),
            estimated_modules=[suite.module],
        )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _write_suite(self, suite: RegressionSuiteData) -> None:
        file_path = self._kb_dir / f"{suite.suite_id}.json"
        lock = FileLock(str(file_path) + ".lock")
        with lock:
            dir_path = file_path.parent
            dir_path.mkdir(parents=True, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(dir=str(dir_path), suffix=".json.tmp")
            try:
                with os.fdopen(fd, "w") as f:
                    json.dump(suite.model_dump(), f, indent=2)
                    f.write("\n")
                os.replace(tmp_path, str(file_path))
            except Exception:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                raise

    def _update_index(self, suite_id: str, suite: RegressionSuiteData) -> None:
        idx = self.load_index()
        idx.suites[suite_id] = RegressionSuiteEntry(
            file=f"{suite_id}.json",
            display_name=suite.display_name,
            module=suite.module,
            test_count=len(suite.tests),
        )
        index_path = self._kb_dir / "index.json"
        lock = FileLock(str(index_path) + ".lock")
        with lock:
            self._kb_dir.mkdir(parents=True, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(dir=str(self._kb_dir), suffix=".json.tmp")
            try:
                with os.fdopen(fd, "w") as f:
                    json.dump(idx.model_dump(), f, indent=2)
                    f.write("\n")
                os.replace(tmp_path, str(index_path))
            except Exception:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                raise


def _generate_suite_id(plan: TestPlan, module: str) -> str:
    """Generate a suite ID from plan name and module."""
    # e.g., "scm-inventory-setup-validation"
    clean_name = plan.plan_name.lower().replace(" ", "-").replace(":", "")
    clean_name = "".join(c for c in clean_name if c.isalnum() or c == "-")
    return f"{module}-{clean_name}"[:60]
