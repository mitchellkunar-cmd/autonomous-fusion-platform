"""Generate structured test reports in JSON and human-readable formats."""

from __future__ import annotations

import json

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from test_agent.schemas import TestReport, TestResult, TestStatus


class ReportGenerator:
    """Produces test reports in JSON and rich console formats."""

    def to_json(self, report: TestReport) -> str:
        """Serialize a test report to JSON."""
        return json.dumps(report.model_dump(), indent=2)

    def to_summary(self, report: TestReport) -> str:
        """Generate a concise human-readable summary."""
        lines: list[str] = [
            f"Test Report: {report.report_name}",
            f"Connection: {report.connection or 'N/A'}",
            f"Timestamp: {report.timestamp}",
            f"Type: {report.source_type.value}",
            "",
            f"Total: {report.total_tests}  |  "
            f"Passed: {report.passed}  |  "
            f"Failed: {report.failed}  |  "
            f"Errors: {report.errors}  |  "
            f"Warnings: {report.warnings}  |  "
            f"Skipped: {report.skipped}",
            "",
        ]

        # Detail failed/error tests
        failures = [r for r in report.results if r.status in (TestStatus.FAILED, TestStatus.ERROR)]
        if failures:
            lines.append("FAILURES:")
            for f in failures:
                lines.append(f"  [{f.status.value}] {f.test_name}")
                lines.append(f"    Endpoint: {f.endpoint_queried}")
                if f.expected:
                    lines.append(f"    Expected: {f.expected}")
                if f.actual:
                    lines.append(f"    Actual:   {f.actual}")
                lines.append(f"    Message:  {f.message}")
                lines.append("")

        # Summary line
        if report.failed == 0 and report.errors == 0:
            lines.append("RESULT: ALL TESTS PASSED")
        else:
            lines.append(f"RESULT: {report.failed + report.errors} ISSUE(S) FOUND")

        return "\n".join(lines)

    def display_rich(self, report: TestReport, console: Console | None = None) -> None:
        """Display a test report using rich formatting."""
        console = console or Console(stderr=True)

        # Header
        status_color = "green" if report.failed == 0 and report.errors == 0 else "red"
        console.print(Panel(
            f"[bold]{report.report_name}[/bold]\n"
            f"Connection: {report.connection or 'N/A'}\n"
            f"Type: {report.source_type.value}\n"
            f"Timestamp: {report.timestamp}",
            title="Test Report",
        ))

        # Summary table
        summary = Table(title="Summary", show_lines=True)
        summary.add_column("Metric", style="bold")
        summary.add_column("Count", justify="right")
        summary.add_row("Total Tests", str(report.total_tests))
        summary.add_row("Passed", f"[green]{report.passed}[/green]")
        summary.add_row("Failed", f"[red]{report.failed}[/red]" if report.failed else "0")
        summary.add_row("Errors", f"[red]{report.errors}[/red]" if report.errors else "0")
        summary.add_row("Warnings", f"[yellow]{report.warnings}[/yellow]" if report.warnings else "0")
        summary.add_row("Skipped", f"[dim]{report.skipped}[/dim]" if report.skipped else "0")
        console.print(summary)

        # Results table
        results = Table(title="Test Results", show_lines=True)
        results.add_column("Status", width=8)
        results.add_column("Test Name")
        results.add_column("Duration")
        results.add_column("Message")

        for r in report.results:
            status_str = _format_status(r.status)
            results.add_row(
                status_str,
                r.test_name,
                f"{r.duration_ms}ms" if r.duration_ms else "-",
                r.message[:80] if r.message else "",
            )
        console.print(results)

        # Failure details
        failures = [r for r in report.results if r.status in (TestStatus.FAILED, TestStatus.ERROR)]
        if failures:
            console.print("\n[red bold]Failure Details:[/red bold]")
            for f in failures:
                detail = Table(title=f"[red]{f.test_name}[/red]", show_lines=True)
                detail.add_column("Field", style="bold")
                detail.add_column("Value")
                detail.add_row("Test ID", f.test_id)
                detail.add_row("Endpoint", f.endpoint_queried)
                detail.add_row("Expected", json.dumps(f.expected, indent=2) if f.expected else "-")
                detail.add_row("Actual", json.dumps(f.actual, indent=2) if f.actual else "-")
                detail.add_row("Message", f.message)
                console.print(detail)

        # Final verdict
        if report.failed == 0 and report.errors == 0:
            console.print(f"\n[{status_color} bold]ALL {report.passed} TESTS PASSED[/{status_color} bold]")
        else:
            console.print(
                f"\n[{status_color} bold]{report.failed + report.errors} ISSUE(S) FOUND "
                f"out of {report.total_tests} tests[/{status_color} bold]"
            )


def _format_status(status: TestStatus) -> str:
    colors = {
        TestStatus.PASSED: "green",
        TestStatus.FAILED: "red",
        TestStatus.ERROR: "red",
        TestStatus.WARNING: "yellow",
        TestStatus.SKIPPED: "dim",
        TestStatus.PENDING: "dim",
    }
    color = colors.get(status, "white")
    return f"[{color}]{status.value}[/{color}]"
