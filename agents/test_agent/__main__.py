"""CLI entry point: python -m test_agent <command> [options]"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console

from test_agent.fusion_client import FusionClient
from test_agent.regression_builder import RegressionBuilder
from test_agent.report_generator import ReportGenerator
from test_agent.schemas import ConnectionProfile, TestType
from test_agent.test_executor import TestExecutor
from test_agent.test_generator import TestGenerator
from test_agent.test_plan_generator import TestPlanGenerator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="test_agent",
        description="Validate Oracle Fusion configurations and data loads",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # ---- validate-fbdi ----
    fbdi_parser = subparsers.add_parser(
        "validate-fbdi", help="Generate validation tests for an FBDI import",
    )
    fbdi_parser.add_argument("--file", required=True, help="Path to FBDI CSV or JSON definition file")
    fbdi_parser.add_argument("--connection", required=True, help="Connection profile name or JSON file path")
    fbdi_parser.add_argument("--ess-request-id", type=int, help="ESS job request ID to monitor")
    fbdi_parser.add_argument("--json", action="store_true", help="Output raw JSON")
    fbdi_parser.add_argument("--save-regression", action="store_true", help="Save passing tests as regression suite")

    # ---- validate-setup ----
    setup_parser = subparsers.add_parser(
        "validate-setup", help="Generate validation tests for a setup plan",
    )
    setup_parser.add_argument("--plan", required=True, help="Path to setup plan JSON file")
    setup_parser.add_argument("--connection", required=True, help="Connection profile name or JSON file path")
    setup_parser.add_argument("--json", action="store_true", help="Output raw JSON")
    setup_parser.add_argument("--save-regression", action="store_true", help="Save passing tests as regression suite")

    # ---- regression ----
    reg_parser = subparsers.add_parser(
        "regression", help="Run a regression test suite",
    )
    reg_parser.add_argument("--suite", required=True, help="Regression suite ID")
    reg_parser.add_argument("--connection", required=True, help="Connection profile name or JSON file path")
    reg_parser.add_argument("--json", action="store_true", help="Output raw JSON")

    # ---- list-suites ----
    subparsers.add_parser("list-suites", help="List available regression test suites")

    args = parser.parse_args(argv)
    console = Console(stderr=True)

    try:
        if args.command == "validate-fbdi":
            return _cmd_validate_fbdi(args, console)
        elif args.command == "validate-setup":
            return _cmd_validate_setup(args, console)
        elif args.command == "regression":
            return _cmd_regression(args, console)
        elif args.command == "list-suites":
            return _cmd_list_suites(args, console)
        else:
            parser.print_help()
            return 1
    except Exception as e:
        if hasattr(args, "json") and args.json:
            print(json.dumps({"error": str(e)}))
        else:
            console.print(f"[red]Error:[/red] {e}")
        return 1


def _cmd_validate_fbdi(args, console: Console) -> int:
    """Generate and optionally execute FBDI validation tests."""
    file_path = Path(args.file)
    with open(file_path) as f:
        file_data = json.load(f)

    generator = TestGenerator()

    # Extract sheet data from file definition
    sheet_data: dict[str, list[dict]] = {}
    record_count = 0
    template_id = file_data.get("template_id", "UNKNOWN")

    for sheet in file_data.get("sheets", []):
        sheet_name = sheet.get("sheet_name", "")
        rows = []
        headers = sheet.get("headers", [])
        for row in sheet.get("rows", []):
            cells = row.get("cells", [])
            row_dict = {c.get("column", ""): c.get("value", "") for c in cells}
            rows.append(row_dict)
        sheet_data[sheet_name] = rows
        record_count += len(rows)

    key_fields = {}
    for sn, rows in sheet_data.items():
        if rows:
            key_fields[sn] = [k for k in rows[0] if any(
                kw in k.lower() for kw in ("code", "number", "name", "id")
            )][:3]

    plan = generator.generate_fbdi_tests(
        template_id=template_id,
        sheet_data=sheet_data,
        record_count=record_count,
        key_fields=key_fields if key_fields else None,
        ess_request_id=args.ess_request_id,
    )

    reporter = ReportGenerator()

    if args.json:
        print(json.dumps({"test_plan": plan.model_dump()}, indent=2))
    else:
        console.print(f"[bold]Generated {plan.total_tests} validation test(s)[/bold] for {template_id}")
        for step in plan.steps:
            tc = step.test_case
            console.print(f"  {step.step_number}. {tc.test_name}")
            console.print(f"     [dim]{tc.pass_criteria}[/dim]")

    return 0


def _cmd_validate_setup(args, console: Console) -> int:
    """Generate validation tests from a setup plan."""
    with open(args.plan) as f:
        plan_data = json.load(f)

    generator = TestGenerator()
    plan = generator.generate_setup_tests(plan_data)

    reporter = ReportGenerator()

    if args.json:
        print(json.dumps({"test_plan": plan.model_dump()}, indent=2))
    else:
        console.print(f"[bold]Generated {plan.total_tests} validation test(s)[/bold]")
        for step in plan.steps:
            tc = step.test_case
            console.print(f"  {step.step_number}. {tc.test_name}")
            console.print(f"     [dim]Endpoint: {tc.endpoint}[/dim]")

    return 0


def _cmd_regression(args, console: Console) -> int:
    """Run a regression test suite."""
    builder = RegressionBuilder()
    plan = builder.suite_to_plan(args.suite)

    reporter = ReportGenerator()

    if args.json:
        print(json.dumps({"test_plan": plan.model_dump()}, indent=2))
    else:
        console.print(
            f"[bold]Regression suite '{args.suite}': {plan.total_tests} test(s)[/bold]"
        )
        for step in plan.steps:
            console.print(f"  {step.step_number}. {step.test_case.test_name}")

    return 0


def _cmd_list_suites(args, console: Console) -> int:
    """List available regression test suites."""
    builder = RegressionBuilder()
    suites = builder.list_suites()

    if not suites:
        console.print("[dim]No regression suites found.[/dim]")
        return 0

    from rich.table import Table
    table = Table(title="Regression Test Suites")
    table.add_column("Suite ID", style="bold")
    table.add_column("Display Name")
    table.add_column("Module")
    table.add_column("Tests", justify="right")

    for suite_id, entry in sorted(suites.items()):
        table.add_row(suite_id, entry.display_name, entry.module, str(entry.test_count))

    console.print(table)
    return 0


def _load_connection(connection_arg: str) -> ConnectionProfile:
    """Load a connection profile from a JSON file or name."""
    path = Path(connection_arg)
    if path.exists() and path.suffix == ".json":
        with open(path) as f:
            return ConnectionProfile.model_validate(json.load(f))
    # Treat as a named profile — look in standard locations
    profile_path = Path.home() / ".fusion" / "connections" / f"{connection_arg}.json"
    if profile_path.exists():
        with open(profile_path) as f:
            return ConnectionProfile.model_validate(json.load(f))
    raise FileNotFoundError(f"Connection profile not found: {connection_arg}")


if __name__ == "__main__":
    sys.exit(main())
