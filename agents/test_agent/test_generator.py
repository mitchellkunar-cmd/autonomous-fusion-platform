"""Generate validation tests from agent outputs (FBDI files, setup plans, config payloads)."""

from __future__ import annotations

import json

from test_agent.schemas import (
    TestCase,
    TestPlan,
    TestPlanStep,
    TestType,
)


class TestGenerator:
    """Generates validation test cases from agent outputs."""

    # ------------------------------------------------------------------
    # FBDI import validation
    # ------------------------------------------------------------------

    def generate_fbdi_tests(
        self,
        template_id: str,
        sheet_data: dict,
        record_count: int,
        key_fields: dict[str, list[str]] | None = None,
        ess_request_id: int | None = None,
    ) -> TestPlan:
        """Generate validation tests for an FBDI import.

        Args:
            template_id: The FBDI template ID (e.g. INV_TRANSACTION).
            sheet_data: Dict mapping sheet_name -> list of row dicts with field values.
            record_count: Total number of records submitted.
            key_fields: Optional dict of sheet_name -> list of key field names to verify.
            ess_request_id: Optional ESS job request ID to monitor.
        """
        tests: list[TestCase] = []
        step_num = 0

        # Test 1: ESS job completion
        if ess_request_id is not None:
            step_num += 1
            tests.append(TestCase(
                test_id=f"FBDI_{template_id}_ESS_COMPLETE",
                test_name=f"ESS job {ess_request_id} completed successfully",
                test_type=TestType.ESS_JOB,
                description=f"Verify the ESS import job {ess_request_id} completed with SUCCEEDED status",
                endpoint=f"/fscmRestApi/resources/11.13.18.05/erpintegrations/{ess_request_id}",
                expected_values={"Phase": "COMPLETED", "Status": "SUCCEEDED"},
                pass_criteria="ESS job phase is COMPLETED and status is SUCCEEDED",
            ))

        # Test 2: Record count verification
        endpoint = _template_to_endpoint(template_id)
        if endpoint:
            step_num += 1
            tests.append(TestCase(
                test_id=f"FBDI_{template_id}_RECORD_COUNT",
                test_name=f"Record count matches source ({record_count} records)",
                test_type=TestType.FBDI_IMPORT,
                description=f"Query target table to verify {record_count} records were loaded",
                endpoint=endpoint,
                expected_values={"count": record_count},
                pass_criteria=f"Record count in target table >= {record_count}",
                dependencies=[f"FBDI_{template_id}_ESS_COMPLETE"] if ess_request_id else [],
            ))

        # Test 3: Key field value verification
        if key_fields:
            for sheet_name, fields in key_fields.items():
                rows = sheet_data.get(sheet_name, [])
                for row_idx, row in enumerate(rows[:5]):  # verify up to 5 rows
                    expected = {f: row.get(f, "") for f in fields if f in row}
                    if expected:
                        step_num += 1
                        tests.append(TestCase(
                            test_id=f"FBDI_{template_id}_ROW_{row_idx}_VALUES",
                            test_name=f"Row {row_idx} key values match for {sheet_name}",
                            test_type=TestType.FBDI_IMPORT,
                            description=f"Verify key field values for row {row_idx} in {sheet_name}",
                            endpoint=endpoint or "",
                            query_params=_build_filter_params(expected),
                            expected_values=expected,
                            pass_criteria=f"Record exists with matching values: {expected}",
                            dependencies=[f"FBDI_{template_id}_RECORD_COUNT"] if endpoint else [],
                        ))

        # Test 4: Error report check
        if ess_request_id is not None:
            step_num += 1
            tests.append(TestCase(
                test_id=f"FBDI_{template_id}_NO_ERRORS",
                test_name="No rejected rows in error report",
                test_type=TestType.ESS_JOB,
                description="Retrieve and check the ESS error report for rejected rows",
                endpoint=f"/fscmRestApi/resources/11.13.18.05/erpintegrations/{ess_request_id}/child/ERPIntegrationErrorReport",
                expected_values={"rows_failed": 0},
                pass_criteria="Error report contains zero rejected rows",
                dependencies=[f"FBDI_{template_id}_ESS_COMPLETE"],
            ))

        steps = [
            TestPlanStep(step_number=i + 1, test_case=tc, rationale=tc.description)
            for i, tc in enumerate(tests)
        ]
        return TestPlan(
            plan_name=f"FBDI Import Validation: {template_id}",
            description=f"Validates the FBDI import for template {template_id} ({record_count} records)",
            source_type=TestType.FBDI_IMPORT,
            steps=steps,
            total_tests=len(steps),
        )

    # ------------------------------------------------------------------
    # Setup configuration validation
    # ------------------------------------------------------------------

    def generate_setup_tests(self, plan: dict) -> TestPlan:
        """Generate validation tests from a setup agent implementation plan.

        Args:
            plan: Serialized ImplementationPlan dict from the setup agent.
        """
        tests: list[TestCase] = []
        steps_data = plan.get("steps", [])

        for step in steps_data:
            task_id = step.get("task_id", "UNKNOWN")
            task_name = step.get("task_name", task_id)
            payload_data = step.get("rest_payload", {})
            endpoint = payload_data.get("endpoint", "")
            payload = payload_data.get("payload", {})

            # Test: configuration exists with expected values
            tests.append(TestCase(
                test_id=f"SETUP_{task_id}_EXISTS",
                test_name=f"Verify {task_name} was created",
                test_type=TestType.SETUP_CONFIG,
                description=f"Query REST API to confirm {task_name} exists with expected values",
                endpoint=endpoint,
                query_params=_build_query_from_payload(payload),
                expected_values=_extract_verifiable_values(payload),
                pass_criteria=f"{task_name} exists and matches configured values",
            ))

            # Test: dependent objects
            deps = step.get("dependencies_met")
            if deps is False:
                tests.append(TestCase(
                    test_id=f"SETUP_{task_id}_DEPS_CHECK",
                    test_name=f"Verify dependencies for {task_name}",
                    test_type=TestType.SETUP_CONFIG,
                    description=f"Check that prerequisite configurations exist for {task_name}",
                    endpoint=endpoint,
                    expected_values={},
                    pass_criteria=f"All dependencies for {task_name} are resolvable",
                    dependencies=[f"SETUP_{d}_EXISTS" for d in step.get("dependency_task_ids", [])],
                ))

        steps = [
            TestPlanStep(step_number=i + 1, test_case=tc, rationale=tc.description)
            for i, tc in enumerate(tests)
        ]
        return TestPlan(
            plan_name=f"Setup Validation: {plan.get('plan_name', 'Unknown')}",
            description=f"Validates setup plan: {plan.get('description', '')}",
            source_type=TestType.SETUP_CONFIG,
            steps=steps,
            total_tests=len(steps),
            estimated_modules=plan.get("estimated_modules", []),
        )

    # ------------------------------------------------------------------
    # Configuration payload validation
    # ------------------------------------------------------------------

    def generate_payload_test(self, payload: dict) -> TestCase:
        """Generate a single validation test from a REST API payload.

        Args:
            payload: Serialized RestPayload dict.
        """
        task_id = payload.get("task_id", "UNKNOWN")
        task_name = payload.get("task_name", task_id)
        endpoint = payload.get("endpoint", "")
        body = payload.get("payload", {})

        return TestCase(
            test_id=f"CONFIG_{task_id}_VERIFY",
            test_name=f"Verify {task_name} configuration",
            test_type=TestType.SETUP_CONFIG,
            description=f"Query {endpoint} to verify {task_name} exists",
            endpoint=endpoint,
            query_params=_build_query_from_payload(body),
            expected_values=_extract_verifiable_values(body),
            pass_criteria=f"{task_name} exists with expected field values",
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_TEMPLATE_ENDPOINT_MAP: dict[str, str] = {
    "INV_TRANSACTION": "/fscmRestApi/resources/11.13.18.05/inventoryTransactions",
    "INV_RECEIPT": "/fscmRestApi/resources/11.13.18.05/receivingReceipts",
    "AP_INVOICE": "/fscmRestApi/resources/11.13.18.05/invoices",
    "GL_JOURNAL": "/fscmRestApi/resources/11.13.18.05/journals",
    "PO_HEADER": "/fscmRestApi/resources/11.13.18.05/purchaseOrders",
    "FA_ADDITION": "/fscmRestApi/resources/11.13.18.05/fixedAssets",
    "WORKER_IMPORT": "/hcmRestApi/resources/11.13.18.05/workers",
}


def _template_to_endpoint(template_id: str) -> str:
    """Map an FBDI template ID to the corresponding REST query endpoint."""
    return _TEMPLATE_ENDPOINT_MAP.get(template_id, "")


def _build_filter_params(expected: dict) -> dict[str, str]:
    """Build Oracle REST API query params from expected values."""
    filters = []
    for k, v in expected.items():
        if isinstance(v, str):
            filters.append(f"{k}='{v}'")
        else:
            filters.append(f"{k}={v}")
    if filters:
        return {"q": ";".join(filters)}
    return {}


def _build_query_from_payload(payload: dict) -> dict[str, str]:
    """Extract filterable fields from a setup payload for querying."""
    # Use name/code fields as query filters
    query_fields = {}
    for key, val in payload.items():
        if any(kw in key.lower() for kw in ("code", "name")) and isinstance(val, str):
            query_fields[key] = val
    return _build_filter_params(query_fields) if query_fields else {}


def _extract_verifiable_values(payload: dict) -> dict:
    """Extract field values from a payload that can be verified after creation."""
    verifiable = {}
    for key, val in payload.items():
        # Skip placeholder values from plan generator
        if isinstance(val, str) and "{{" in val:
            continue
        verifiable[key] = val
    return verifiable
