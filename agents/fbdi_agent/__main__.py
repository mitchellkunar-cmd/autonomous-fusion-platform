"""CLI entry point: python -m fbdi_agent 'Create an inventory transfer file...'"""

from __future__ import annotations

import argparse
import json
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.file_generator import FileGenerator
from fbdi_agent.multi_sheet_handler import MultiSheetHandler
from fbdi_agent.schemas import FbdiFileDefinition
from fbdi_agent.template_resolver import TemplateResolver
from fbdi_agent.validator import FbdiValidator
from otbi_agent.gateway_client import GatewayClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fbdi_agent",
        description="Generate Oracle Fusion FBDI import files from natural language",
    )
    parser.add_argument("query", help="Natural language description of the FBDI file to generate")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of rich display")
    parser.add_argument("--output-dir", type=str, help="Write CSV files to this directory")
    parser.add_argument("--gateway-url", type=str, default="http://localhost:8080", help="Gateway URL")
    args = parser.parse_args(argv)

    console = Console(stderr=True)
    client = GatewayClient(base_url=args.gateway_url)
    kb = FbdiKnowledgeBase()

    try:
        # Step 1: Resolve template
        resolver = TemplateResolver(client, kb)
        with console.status("Resolving FBDI template..."):
            resolved = resolver.resolve(args.query)

        if not args.json:
            console.print(
                f"[bold]Template:[/bold] {resolved.template_display_name} "
                f"({resolved.template_id}) [dim]confidence={resolved.confidence:.0%}[/dim]"
            )

        # Step 2: Generate file data
        generator = FileGenerator(client, kb)
        with console.status("Generating FBDI data..."):
            file_def = generator.generate(args.query, resolved)

        # Step 3: Validate
        validator = FbdiValidator(kb)
        validation = validator.validate(file_def)

        if args.json:
            output = {
                "file_definition": file_def.model_dump(),
                "validation": validation.model_dump(),
            }
            print(json.dumps(output, indent=2))
        else:
            _display_rich(console, file_def, validation)

        # Step 4: Optionally write CSV files
        if args.output_dir:
            handler = MultiSheetHandler(kb)
            from pathlib import Path

            written = handler.write_files(file_def, Path(args.output_dir))
            if not args.json:
                console.print(f"\n[green]Wrote {len(written)} CSV file(s):[/green]")
                for p in written:
                    console.print(f"  {p}")

        return 0
    except Exception as e:
        if args.json:
            print(json.dumps({"error": str(e)}))
        else:
            console.print(f"[red]Error:[/red] {e}")
        return 1
    finally:
        client.close()


def _display_rich(console: Console, file_def: FbdiFileDefinition, validation) -> None:
    """Display the FBDI file definition using rich formatting."""
    console.print(Panel(file_def.description, title="Generated FBDI File"))

    for sheet in file_def.sheets:
        table = Table(title=f"Sheet: {sheet.sheet_name}", show_lines=True)
        for header in sheet.headers:
            table.add_column(header)
        for row in sheet.rows:
            cell_map = {cell.column: cell.value for cell in row.cells}
            table.add_row(*[cell_map.get(h, "") for h in sheet.headers])
        console.print(table)

    if not validation.valid:
        console.print("\n[yellow]Validation Issues:[/yellow]")
        for err in validation.errors:
            console.print(f"  [red]ERROR:[/red] {err}")
        for warn in validation.warnings:
            console.print(f"  [yellow]WARN:[/yellow] {warn}")
        for mismatch in validation.type_mismatches:
            console.print(f"  [yellow]TYPE:[/yellow] {mismatch}")
    else:
        console.print("\n[green]Validation: PASSED[/green]")

    if file_def.warnings:
        console.print("\n[yellow]Warnings:[/yellow]")
        for w in file_def.warnings:
            console.print(f"  {w}")


if __name__ == "__main__":
    sys.exit(main())
