"""CLI entry point: python -m setup_agent 'Set up a new inventory organization...'"""

from __future__ import annotations

import argparse
import json
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

from otbi_agent.gateway_client import GatewayClient
from setup_agent.dependency_engine import DependencyEngine
from setup_agent.plan_generator import PlanGenerator
from setup_agent.schemas import ImplementationPlan
from setup_agent.setup_knowledge_base import SetupKnowledgeBase
from setup_agent.task_resolver import TaskResolver
from setup_agent.validator import SetupValidator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="setup_agent",
        description="Generate Oracle Fusion setup configuration plans from natural language",
    )
    parser.add_argument("instruction", help="Natural language setup instruction")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of rich display")
    parser.add_argument("--simple", action="store_true", help="Use deterministic plan generation (no LLM for payloads)")
    parser.add_argument("--gateway-url", type=str, default="http://localhost:8080", help="Gateway URL")
    args = parser.parse_args(argv)

    console = Console(stderr=True)
    client = GatewayClient(base_url=args.gateway_url)
    kb = SetupKnowledgeBase()

    try:
        # Step 1: Resolve tasks
        resolver = TaskResolver(client, kb)
        with console.status("Resolving setup tasks..."):
            resolved = resolver.resolve(args.instruction)

        if not args.json:
            console.print(
                f"[bold]Resolved {len(resolved.tasks)} task(s)[/bold] "
                f"[dim]confidence={resolved.confidence:.0%}[/dim]"
            )

        # Step 2: Check dependencies
        dep_engine = DependencyEngine(kb)
        missing = dep_engine.validate_dependencies(resolved)
        if missing and not args.json:
            console.print(f"[yellow]Missing prerequisites: {', '.join(missing)}[/yellow]")

        # Step 3: Generate plan (always dry-run)
        plan_gen = PlanGenerator(client, kb)
        with console.status("Generating implementation plan..."):
            if args.simple:
                plan = plan_gen.generate_simple_plan(args.instruction, resolved)
            else:
                plan = plan_gen.generate_plan(args.instruction, resolved)

        # Step 4: Validate
        validator = SetupValidator(kb)
        validation = validator.validate_plan(plan)

        # Step 5: Output
        if args.json:
            output = {
                "plan": plan.model_dump(),
                "validation": validation.model_dump(),
            }
            print(json.dumps(output, indent=2))
        else:
            _display_rich(console, plan, validation)

        return 0
    except Exception as e:
        if args.json:
            print(json.dumps({"error": str(e)}))
        else:
            console.print(f"[red]Error:[/red] {e}")
        return 1
    finally:
        client.close()


def _display_rich(console: Console, plan: ImplementationPlan, validation) -> None:
    console.print(Panel(
        f"{plan.description}\n\n"
        f"[bold]Total API calls:[/bold] {plan.total_api_calls}\n"
        f"[bold]Modules:[/bold] {', '.join(plan.estimated_modules)}\n"
        f"[bold]Mode:[/bold] {'DRY RUN' if plan.dry_run else 'LIVE'}",
        title=f"[bold]{plan.plan_name}[/bold]",
    ))

    for step in plan.steps:
        table = Table(title=f"Step {step.step_number}: {step.task_name}", show_lines=True)
        table.add_column("Field", style="bold")
        table.add_column("Value")
        table.add_row("Task ID", step.task_id)
        table.add_row("HTTP", f"{step.rest_payload.http_method} {step.rest_payload.endpoint}")
        table.add_row("Payload", json.dumps(step.rest_payload.payload, indent=2))
        table.add_row("Expected", step.expected_result)
        table.add_row("Rollback", step.rollback_approach)
        console.print(table)

    if not validation.valid:
        console.print("\n[yellow]Validation Issues:[/yellow]")
        for err in validation.errors:
            console.print(f"  [red]ERROR:[/red] {err}")
        for warn in validation.warnings:
            console.print(f"  [yellow]WARN:[/yellow] {warn}")
    else:
        console.print("\n[green]Validation: PASSED[/green]")

    if plan.warnings:
        console.print("\n[yellow]Plan Warnings:[/yellow]")
        for w in plan.warnings:
            console.print(f"  {w}")

    console.print(
        "\n[dim]This is a DRY RUN. No changes have been made. "
        "Review the plan and payloads before executing.[/dim]"
    )


if __name__ == "__main__":
    sys.exit(main())
