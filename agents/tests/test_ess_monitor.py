"""Tests for the ESS job monitor."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from test_agent.ess_monitor import EssMonitor, _parse_error_report, _parse_phase
from test_agent.fusion_client import FusionClient
from test_agent.schemas import EssJobPhase


@pytest.fixture
def mock_fusion_client() -> MagicMock:
    return MagicMock(spec=FusionClient)


class TestEssMonitor:

    def test_get_status_completed(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.get_ess_job_status.return_value = {
            "JobName": "ImportInventoryTransactions",
            "Phase": "COMPLETED",
            "Status": "SUCCEEDED",
            "StartTime": "2024-01-15T10:00:00Z",
            "EndTime": "2024-01-15T10:05:00Z",
        }
        monitor = EssMonitor(mock_fusion_client)
        status = monitor.get_status(12345)

        assert status.request_id == 12345
        assert status.phase == EssJobPhase.COMPLETED
        assert status.status == "SUCCEEDED"
        assert status.job_name == "ImportInventoryTransactions"

    def test_get_status_running(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.get_ess_job_status.return_value = {
            "Phase": "RUNNING",
            "Status": "",
        }
        monitor = EssMonitor(mock_fusion_client)
        status = monitor.get_status(99)
        assert status.phase == EssJobPhase.RUNNING

    def test_get_error_report(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.get_ess_job_status.return_value = {
            "JobName": "Import",
            "Phase": "COMPLETED",
            "Status": "WARNING",
        }
        mock_fusion_client.get_ess_error_report.return_value = (
            "Row 1: Column 'Amount' - ORA-01722: invalid number\n"
            "Row 5: FND-0001: Required field ORGANIZATION_CODE is missing\n"
        )
        monitor = EssMonitor(mock_fusion_client)
        report = monitor.get_error_report(12345)

        assert report.rows_failed == 2
        assert report.errors[0].row_number == 1
        assert report.errors[0].column == "Amount"
        assert "invalid number" in report.errors[0].error_message
        assert report.errors[1].row_number == 5
        assert report.errors[1].error_code == "FND-0001"

    def test_get_failed_rows(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.get_ess_job_status.return_value = {
            "Phase": "COMPLETED", "Status": "ERROR",
        }
        mock_fusion_client.get_ess_error_report.return_value = "Row 3: invalid data\n"
        monitor = EssMonitor(mock_fusion_client)
        rows = monitor.get_failed_rows(123)
        assert len(rows) == 1
        assert rows[0].row_number == 3

    def test_empty_error_report(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.get_ess_job_status.return_value = {
            "Phase": "COMPLETED", "Status": "SUCCEEDED",
        }
        mock_fusion_client.get_ess_error_report.return_value = ""
        monitor = EssMonitor(mock_fusion_client)
        report = monitor.get_error_report(12345)
        assert report.rows_failed == 0
        assert report.errors == []


class TestParsePhase:

    def test_known_phases(self) -> None:
        assert _parse_phase("COMPLETED") == EssJobPhase.COMPLETED
        assert _parse_phase("RUNNING") == EssJobPhase.RUNNING
        assert _parse_phase("ERROR") == EssJobPhase.ERROR
        assert _parse_phase("WAIT") == EssJobPhase.WAIT

    def test_case_insensitive(self) -> None:
        assert _parse_phase("completed") == EssJobPhase.COMPLETED
        assert _parse_phase("Running") == EssJobPhase.RUNNING

    def test_fuzzy_matching(self) -> None:
        assert _parse_phase("Completed Successfully") == EssJobPhase.COMPLETED
        assert _parse_phase("Error Occurred") == EssJobPhase.ERROR


class TestParseErrorReport:

    def test_parse_row_column_error(self) -> None:
        text = "Row 5: Column 'Amount' - ORA-01722: invalid number"
        errors = _parse_error_report(text)
        assert len(errors) == 1
        assert errors[0].row_number == 5
        assert errors[0].column == "Amount"
        assert errors[0].error_code == "ORA-01722"

    def test_parse_row_error_code(self) -> None:
        text = "Row 10: FND-0001: Required field is missing"
        errors = _parse_error_report(text)
        assert len(errors) == 1
        assert errors[0].row_number == 10
        assert errors[0].error_code == "FND-0001"

    def test_parse_record_format(self) -> None:
        text = "Record 3, TRANSACTION_DATE: Value is invalid"
        errors = _parse_error_report(text)
        assert len(errors) == 1
        assert errors[0].row_number == 3

    def test_parse_line_format(self) -> None:
        text = "Line 7: some error occurred"
        errors = _parse_error_report(text)
        assert len(errors) == 1
        assert errors[0].row_number == 7

    def test_parse_multiple_errors(self) -> None:
        text = "Row 1: error one\nRow 2: error two\nRow 3: error three"
        errors = _parse_error_report(text)
        assert len(errors) == 3

    def test_parse_empty_text(self) -> None:
        assert _parse_error_report("") == []
        assert _parse_error_report("   ") == []

    def test_generic_error_line(self) -> None:
        text = "Import failed due to invalid data"
        errors = _parse_error_report(text)
        assert len(errors) == 1
        assert errors[0].row_number == 0
