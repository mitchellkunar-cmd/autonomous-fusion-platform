"""Load and query the Oracle Fusion FBDI template knowledge base."""

from __future__ import annotations

import json
from pathlib import Path

from fbdi_agent.schemas import (
    FbdiColumnDef,
    FbdiKnowledgeBaseIndex,
    FbdiModuleData,
    FbdiSheet,
    FbdiTemplate,
)


class FbdiKnowledgeBase:
    """Loads FBDI template metadata from JSON files on disk."""

    def __init__(self, kb_dir: Path | None = None) -> None:
        self.kb_dir = kb_dir or Path(__file__).parent.parent / "knowledge_base" / "fbdi"
        self._index: FbdiKnowledgeBaseIndex | None = None
        self._modules: dict[str, FbdiModuleData] = {}

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load_index(self) -> FbdiKnowledgeBaseIndex:
        if self._index is None:
            with open(self.kb_dir / "index.json") as f:
                self._index = FbdiKnowledgeBaseIndex.model_validate(json.load(f))
        return self._index

    def load_module(self, module_name: str) -> FbdiModuleData:
        if module_name not in self._modules:
            idx = self.load_index()
            if module_name not in idx.modules:
                raise KeyError(f"Unknown FBDI module: {module_name}")
            module_path = self.kb_dir / idx.modules[module_name].file
            with open(module_path) as f:
                self._modules[module_name] = FbdiModuleData.model_validate(json.load(f))
        return self._modules[module_name]

    def reload(self) -> None:
        """Force reload from disk (e.g. after KB update)."""
        self._index = None
        self._modules.clear()

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_all_templates(self) -> list[FbdiTemplate]:
        idx = self.load_index()
        result: list[FbdiTemplate] = []
        for module_name in idx.modules:
            mod = self.load_module(module_name)
            result.extend(mod.templates)
        return result

    def find_template(self, template_id: str) -> FbdiTemplate | None:
        for tmpl in self.get_all_templates():
            if tmpl.template_id == template_id:
                return tmpl
        return None

    def find_sheet(self, template_id: str, sheet_name: str) -> FbdiSheet | None:
        tmpl = self.find_template(template_id)
        if tmpl is None:
            return None
        for sheet in tmpl.sheets:
            if sheet.sheet_name == sheet_name:
                return sheet
        return None

    def find_column(self, template_id: str, sheet_name: str, column_name: str) -> FbdiColumnDef | None:
        sheet = self.find_sheet(template_id, sheet_name)
        if sheet is None:
            return None
        for col in sheet.columns:
            if col.name == column_name:
                return col
        return None

    def get_required_columns(self, template_id: str, sheet_name: str) -> list[FbdiColumnDef]:
        sheet = self.find_sheet(template_id, sheet_name)
        if sheet is None:
            return []
        return [col for col in sheet.columns if col.required]

    def get_template_for_module(self, module_name: str) -> list[FbdiTemplate]:
        try:
            mod = self.load_module(module_name)
            return mod.templates
        except KeyError:
            return []

    # ------------------------------------------------------------------
    # Prompt helpers
    # ------------------------------------------------------------------

    def get_template_summary(self) -> str:
        """Compact text summary of every module and template for LLM prompts."""
        idx = self.load_index()
        parts: list[str] = []
        for module_name, meta in idx.modules.items():
            mod = self.load_module(module_name)
            parts.append(f"## {meta.display_name} ({module_name})")
            for tmpl in mod.templates:
                sheet_names = ", ".join(s.sheet_name for s in tmpl.sheets)
                parts.append(f"- {tmpl.template_id}: {tmpl.display_name}")
                parts.append(f"  Description: {tmpl.description}")
                parts.append(f"  Sheets: {sheet_names}")
            parts.append("")
        return "\n".join(parts)

    def get_template_detail(self, template_id: str) -> str:
        """Detailed column-level info for a specific template, for LLM prompts."""
        tmpl = self.find_template(template_id)
        if tmpl is None:
            return f"Template {template_id} not found."
        parts: list[str] = [
            f"# {tmpl.display_name} ({tmpl.template_id})",
            f"Description: {tmpl.description}",
            f"Interface table: {tmpl.interface_table}",
            "",
        ]
        if tmpl.common_defaults:
            defaults = ", ".join(f"{k}={v}" for k, v in tmpl.common_defaults.items())
            parts.append(f"Common defaults: {defaults}")
            parts.append("")
        for sheet in tmpl.sheets:
            parts.append(f"## Sheet: {sheet.sheet_name}")
            parts.append(f"Description: {sheet.description}")
            if sheet.control_columns:
                parts.append(f"Control columns: {', '.join(sheet.control_columns)}")
            parts.append("Columns:")
            for col in sheet.columns:
                req = " [REQUIRED]" if col.required else ""
                max_len = f" (max {col.max_length})" if col.max_length else ""
                parts.append(f"  - {col.name} ({col.data_type.value}{max_len}){req}: {col.description}")
            parts.append("")
        if tmpl.related_templates:
            parts.append(f"Related templates: {', '.join(tmpl.related_templates)}")
        return "\n".join(parts)
