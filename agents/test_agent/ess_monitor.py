"""Monitor Oracle ESS (Enterprise Scheduler Service) job status and parse errors."""

from __future__ import annotations

import re
import time

from test_agent.fusion_client import FusionClient
from test_agent.schemas import (
    EssErrorRow,
    EssJobPhase,
    EssJobReport,
    EssJobStatus,
)


class EssMonitor:
    """Monitors ESS import jobs and parses error reports."""

    # Terminal phases — stop polling once we reach one of these
    _TERMINAL_PHASES = {
        EssJobPhase.COMPLETED,
        EssJobPhase.ERROR,
        EssJobPhase.EXPIRED,
        EssJobPhase.CANCELED,
    }

    def __init__(self, client: FusionClient) -> None:
        self._client = client

    def get_status(self, request_id: int) -> EssJobStatus:
        """Get the current status of an ESS job."""
        data = self._client.get_ess_job_status(request_id)
        return EssJobStatus(
            request_id=request_id,
            job_name=data.get("JobName", data.get("jobName", "")),
            phase=_parse_phase(data.get("Phase", data.get("phase", "RUNNING"))),
            status=data.get("Status", data.get("status", "")),
            start_time=data.get("StartTime", data.get("startTime", "")),
            end_time=data.get("EndTime", data.get("endTime", "")),
        )

    def poll_until_complete(
        self,
        request_id: int,
        poll_interval_seconds: int = 30,
        max_polls: int = 60,
    ) -> EssJobStatus:
        """Poll ESS job status until it reaches a terminal phase.

        Args:
            request_id: The ESS request ID to monitor.
            poll_interval_seconds: Seconds between polls.
            max_polls: Maximum number of polls before giving up.

        Returns:
            Final EssJobStatus.
        """
        for _ in range(max_polls):
            status = self.get_status(request_id)
            if status.phase in self._TERMINAL_PHASES:
                return status
            time.sleep(poll_interval_seconds)

        # Timed out — return last status
        return self.get_status(request_id)

    def get_error_report(self, request_id: int) -> EssJobReport:
        """Retrieve and parse the error report for an ESS job.

        Returns an EssJobReport with parsed row-level errors.
        """
        status = self.get_status(request_id)
        raw_text = self._client.get_ess_error_report(request_id)
        errors = _parse_error_report(raw_text)

        rows_failed = len(errors)
        # Try to extract counts from status
        total_submitted = 0
        rows_succeeded = 0

        return EssJobReport(
            request_id=request_id,
            job_name=status.job_name,
            phase=status.phase,
            status=status.status,
            total_rows_submitted=total_submitted,
            rows_succeeded=rows_succeeded,
            rows_failed=rows_failed,
            errors=errors,
            raw_error_text=raw_text,
        )

    def get_failed_rows(self, request_id: int) -> list[EssErrorRow]:
        """Convenience: get just the list of failed row errors."""
        report = self.get_error_report(request_id)
        return report.errors


def _parse_phase(phase_str: str) -> EssJobPhase:
    """Parse a phase string into an EssJobPhase enum."""
    normalized = phase_str.upper().strip()
    try:
        return EssJobPhase(normalized)
    except ValueError:
        # Map common variations
        if "COMPLET" in normalized:
            return EssJobPhase.COMPLETED
        if "RUN" in normalized:
            return EssJobPhase.RUNNING
        if "ERR" in normalized:
            return EssJobPhase.ERROR
        if "WAIT" in normalized:
            return EssJobPhase.WAIT
        return EssJobPhase.RUNNING


def _parse_error_report(raw_text: str) -> list[EssErrorRow]:
    """Parse row-level errors from an ESS error report text.

    Common ESS error report formats:
    - "Row 5: Column 'Amount' - ORA-01722: invalid number"
    - "Record 12, TRANSACTION_DATE: Value '2024-13-01' is not a valid date"
    - "Line 3: FND-0001: Required field ORGANIZATION_CODE is missing"
    """
    if not raw_text or not raw_text.strip():
        return []

    errors: list[EssErrorRow] = []

    # Pattern: "Row N:" or "Record N," or "Line N:"
    row_pattern = re.compile(
        r"(?:Row|Record|Line)\s+(\d+)\s*[,:]\s*"
        r"(?:Column\s+'?(\w+)'?\s*[-:]\s*)?"
        r"(?:(\w+-\d+)\s*:\s*)?"
        r"(.+)",
        re.IGNORECASE,
    )

    for line in raw_text.strip().splitlines():
        line = line.strip()
        if not line:
            continue

        match = row_pattern.match(line)
        if match:
            row_num = int(match.group(1))
            column = match.group(2) or ""
            error_code = match.group(3) or ""
            message = match.group(4).strip()
            errors.append(EssErrorRow(
                row_number=row_num,
                column=column,
                error_code=error_code,
                error_message=message,
            ))
        elif line and any(kw in line.lower() for kw in ("error", "failed", "rejected", "invalid")):
            # Generic error line without row number
            errors.append(EssErrorRow(
                row_number=0,
                error_message=line,
            ))

    return errors
