"""Pydantic models shared across all test agent components."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Connection profile
# ---------------------------------------------------------------------------


class ConnectionProfile(BaseModel):
    """Oracle Fusion instance connection details."""
    name: str
    base_url: str  # e.g. https://fa-xxxx.oraclecloud.com
    username: str
    password: str = ""  # optional if using token
    auth_token: str = ""  # optional bearer token


# ---------------------------------------------------------------------------
# Test cases and results
# ---------------------------------------------------------------------------


class TestStatus(str, Enum):
    PENDING = "PENDING"
    PASSED = "PASSED"
    FAILED = "FAILED"
    WARNING = "WARNING"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


class TestType(str, Enum):
    FBDI_IMPORT = "FBDI_IMPORT"
    SETUP_CONFIG = "SETUP_CONFIG"
    REGRESSION = "REGRESSION"
    SNAPSHOT_COMPARISON = "SNAPSHOT_COMPARISON"
    ESS_JOB = "ESS_JOB"


class TestCase(BaseModel):
    """A single validation test case."""
    test_id: str
    test_name: str
    test_type: TestType
    description: str
    endpoint: str  # REST API endpoint to query
    http_method: str = "GET"
    query_params: dict[str, str] = {}
    expected_values: dict[str, str | int | float | bool | None] = {}
    pass_criteria: str  # human-readable pass/fail criteria
    dependencies: list[str] = []  # test_ids that must pass first


class TestResult(BaseModel):
    """Result of executing a single test case."""
    test_id: str
    test_name: str
    status: TestStatus
    expected: dict[str, str | int | float | bool | None] = {}
    actual: dict[str, str | int | float | bool | None] = {}
    endpoint_queried: str = ""
    message: str = ""
    duration_ms: int = 0


# ---------------------------------------------------------------------------
# Test plan
# ---------------------------------------------------------------------------


class TestPlanStep(BaseModel):
    """A step in a validation test plan."""
    step_number: int
    test_case: TestCase
    rationale: str  # why this test is needed


class TestPlan(BaseModel):
    """Structured test plan for validating a complex operation."""
    plan_name: str
    description: str
    source_type: TestType  # what we're validating
    steps: list[TestPlanStep]
    total_tests: int
    estimated_modules: list[str] = []


# ---------------------------------------------------------------------------
# Test report
# ---------------------------------------------------------------------------


class TestReport(BaseModel):
    """Complete test execution report."""
    report_name: str
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat().replace("+00:00", "Z"))
    connection: str = ""  # connection profile name
    source_type: TestType
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    warnings: int = 0
    errors: int = 0
    skipped: int = 0
    results: list[TestResult] = []
    summary: str = ""


# ---------------------------------------------------------------------------
# Regression suite
# ---------------------------------------------------------------------------


class RegressionTest(BaseModel):
    """A saved regression test case."""
    test_id: str
    test_name: str
    module: str
    test_type: TestType
    description: str
    endpoint: str
    http_method: str = "GET"
    query_params: dict[str, str] = {}
    expected_values: dict[str, str | int | float | bool | None] = {}
    pass_criteria: str
    created_from: str = ""  # source plan or file that generated this test
    tags: list[str] = []


class RegressionSuiteIndex(BaseModel):
    """Index of available regression test suites."""
    version: str = "1.0"
    suites: dict[str, RegressionSuiteEntry] = {}


class RegressionSuiteEntry(BaseModel):
    """Entry in the regression suite index."""
    file: str
    display_name: str
    module: str
    test_count: int


class RegressionSuiteData(BaseModel):
    """A complete regression test suite."""
    suite_id: str
    display_name: str
    module: str
    tests: list[RegressionTest]


# ---------------------------------------------------------------------------
# ESS job monitoring
# ---------------------------------------------------------------------------


class EssJobPhase(str, Enum):
    """ESS job lifecycle phases."""
    WAIT = "WAIT"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    ERROR = "ERROR"
    EXPIRED = "EXPIRED"
    CANCELING = "CANCELING"
    CANCELED = "CANCELED"
    PAUSED = "PAUSED"


class EssJobStatus(BaseModel):
    """Status of an Oracle ESS (Enterprise Scheduler Service) job."""
    request_id: int
    job_name: str = ""
    phase: EssJobPhase
    status: str = ""  # SUCCEEDED, WARNING, ERROR, etc.
    start_time: str = ""
    end_time: str = ""
    error_report_url: str = ""


class EssErrorRow(BaseModel):
    """A single row-level error from an ESS import job."""
    row_number: int
    column: str = ""
    error_code: str = ""
    error_message: str
    severity: str = "ERROR"


class EssJobReport(BaseModel):
    """Complete report on an ESS job including parsed errors."""
    request_id: int
    job_name: str = ""
    phase: EssJobPhase
    status: str
    total_rows_submitted: int = 0
    rows_succeeded: int = 0
    rows_failed: int = 0
    errors: list[EssErrorRow] = []
    raw_error_text: str = ""


# ---------------------------------------------------------------------------
# Snapshot / comparison
# ---------------------------------------------------------------------------


class Snapshot(BaseModel):
    """A point-in-time snapshot of Fusion state."""
    snapshot_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat().replace("+00:00", "Z"))
    description: str
    endpoints_queried: list[str] = []
    data: dict[str, list[dict]] = {}  # endpoint -> list of records


class ComparisonResult(BaseModel):
    """Result of comparing two snapshots."""
    before_snapshot_id: str
    after_snapshot_id: str
    total_endpoints: int = 0
    changes_detected: int = 0
    added_records: dict[str, int] = {}  # endpoint -> count of new records
    removed_records: dict[str, int] = {}
    modified_records: dict[str, int] = {}
    details: list[str] = []  # human-readable change descriptions
    side_effects: list[str] = []  # unexpected changes
