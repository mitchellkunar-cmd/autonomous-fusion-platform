"""Load and query the Oracle Fusion OTBI knowledge base."""

from __future__ import annotations

import json
from pathlib import Path

from otbi_agent.schemas import (
    ColumnDef,
    KnowledgeBaseIndex,
    ModuleData,
    SubjectArea,
)


class KnowledgeBase:
    """Loads OTBI subject-area metadata from JSON files on disk."""

    def __init__(self, kb_dir: Path | None = None) -> None:
        self.kb_dir = kb_dir or Path(__file__).parent
        self._index: KnowledgeBaseIndex | None = None
        self._modules: dict[str, ModuleData] = {}

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load_index(self) -> KnowledgeBaseIndex:
        if self._index is None:
            with open(self.kb_dir / "index.json") as f:
                self._index = KnowledgeBaseIndex.model_validate(json.load(f))
        return self._index

    def load_module(self, module_name: str) -> ModuleData:
        if module_name not in self._modules:
            idx = self.load_index()
            if module_name not in idx.modules:
                raise KeyError(f"Unknown module: {module_name}")
            module_path = self.kb_dir / idx.modules[module_name].file
            with open(module_path) as f:
                self._modules[module_name] = ModuleData.model_validate(json.load(f))
        return self._modules[module_name]

    def reload(self) -> None:
        """Force reload from disk (e.g. after KB update)."""
        self._index = None
        self._modules.clear()

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_all_subject_areas(self) -> list[SubjectArea]:
        idx = self.load_index()
        result: list[SubjectArea] = []
        for module_name in idx.modules:
            mod = self.load_module(module_name)
            result.extend(mod.subject_areas)
        return result

    def find_subject_area(self, subject_area_id: str) -> SubjectArea | None:
        for sa in self.get_all_subject_areas():
            if sa.id == subject_area_id:
                return sa
        return None

    def find_column(self, subject_area_id: str, column_name: str) -> ColumnDef | None:
        sa = self.find_subject_area(subject_area_id)
        if sa is None:
            return None
        for col in sa.columns:
            if col.name == column_name:
                return col
        return None

    # ------------------------------------------------------------------
    # Prompt helpers
    # ------------------------------------------------------------------

    def get_module_summary(self) -> str:
        """Return a compact text summary of every module and subject area.

        Designed to fit within an LLM system prompt. Lists modules, subject
        areas (ID + display name), and column names (without full metadata).
        """
        idx = self.load_index()
        parts: list[str] = []
        for module_name, meta in idx.modules.items():
            mod = self.load_module(module_name)
            parts.append(f"## {meta.display_name} ({module_name})")
            for sa in mod.subject_areas:
                col_names = ", ".join(c.name for c in sa.columns)
                parts.append(f"- {sa.id}")
                parts.append(f"  Display: {sa.display_name}")
                parts.append(f"  Columns: {col_names}")
            parts.append("")
        return "\n".join(parts)
