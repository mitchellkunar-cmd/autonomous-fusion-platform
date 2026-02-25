"""CLI entry point: python -m agents.otbi_agent 'Show me all open invoices...'"""

from __future__ import annotations

import argparse
import json
import sys

from rich.console import Console
from rich.json import JSON as RichJSON
from rich.panel import Panel

from knowledge_base import KnowledgeBase
from otbi_agent.analysis_builder import AnalysisBuilder
from otbi_agent.gateway_client import GatewayClient
from otbi_agent.kb_updater import KBUpdater
from otbi_agent.subject_area_resolver import SubjectAreaResolver
from otbi_agent.validator import Validator


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="otbi_agent",
        description="Generate OTBI analysis definitions from natural language.",
    )
    parser.add_argument("query", help="Natural language description of the OTBI analysis")
    parser.add_argument("--json", action="store_true", help="Output raw JSON only")
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Prompt to confirm and learn unknown columns",
    )
    parser.add_argument(
        "--gateway-url",
        default="http://localhost:8080",
        help="Gateway base URL (default: http://localhost:8080)",
    )
    args = parser.parse_args(argv)

    console = Console(stderr=True)
    client = GatewayClient(base_url=args.gateway_url)

    try:
        kb = KnowledgeBase()
        resolver = SubjectAreaResolver(client, kb)
        builder = AnalysisBuilder(client, kb)
        validator = Validator(kb)
        updater = KBUpdater(kb)

        # 1. Resolve subject area
        if not args.json:
            console.print("[bold]Resolving subject area...[/bold]")
        resolved = resolver.resolve(args.query)
        if not args.json:
            console.print(f"  Module: [cyan]{resolved.module}[/cyan]")
            console.print(f"  Subject Area: [cyan]{resolved.subject_area_display_name}[/cyan]")
            console.print(f"  Confidence: [cyan]{resolved.confidence:.0%}[/cyan]")

        # 2. Build analysis
        if not args.json:
            console.print("[bold]Building analysis definition...[/bold]")
        analysis = builder.build(args.query, resolved)

        # 3. Validate
        validation = validator.validate(analysis)
        analysis.warnings = validation.warnings

        # 4. Output
        if args.json:
            print(json.dumps(analysis.model_dump(), indent=2))
        else:
            console.print(
                Panel(
                    RichJSON(analysis.model_dump_json(indent=2)),
                    title="OTBI Analysis Definition",
                    border_style="green" if validation.valid else "yellow",
                )
            )
            if validation.warnings:
                console.print()
                for w in validation.warnings:
                    console.print(f"  [yellow]WARNING:[/yellow] {w}")

        # 5. Learn unknown columns
        if args.confirm and validation.unknown_columns:
            console.print()
            answer = console.input(
                f"[bold]Add {len(validation.unknown_columns)} unknown columns to knowledge base? [y/N][/bold] "
            )
            if answer.strip().lower() == "y":
                added = updater.learn_columns(
                    analysis.subject_area, analysis.columns, resolved.module
                )
                console.print(f"  [green]Added {len(added)} columns to knowledge base[/green]")

        return 0

    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        if args.json:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
        else:
            console.print(f"[red]Error:[/red] {exc}")
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
