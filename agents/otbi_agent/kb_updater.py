"""Learn new columns and subject areas from confirmed analyses."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from filelock import FileLock

from knowledge_base import KnowledgeBase
from otbi_agent.schemas import AnalysisColumn

# Prefix → module mapping for subject area ID resolution.
_PREFIX_TO_MODULE = {
    "oracle.apps.fscm": "financials",
    "oracle.apps.hcm": "hcm",
    "oracle.apps.prc": "procurement",
    "oracle.apps.crm": "cx",
}


class KBUpdater:
    """Persist newly-discovered columns/subject areas back to the KB JSON files."""

    def __init__(self, kb: KnowledgeBase) -> None:
        self.kb = kb

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def learn_columns(
        self,
        subject_area_id: str,
        columns: list[AnalysisColumn],
        module_name: str | None = None,
    ) -> list[str]:
        """Add previously-unknown columns to an existing subject area.

        Returns the list of column names that were actually added.
        """
        module_name, module_path = self._resolve_module_file(subject_area_id, module_name)
        lock = FileLock(str(module_path) + ".lock", timeout=10)

        added: list[str] = []
        with lock:
            data = self._read_json(module_path)

            # Find the subject area in the module data
            for sa in data.get("subject_areas", []):
                if sa["id"] != subject_area_id:
                    continue
                existing_names = {c["name"] for c in sa.get("columns", [])}
                for col in columns:
                    if col.name not in existing_names:
                        sa["columns"].append({
                            "name": col.name,
                            "display_name": col.display_name,
                            "data_type": "VARCHAR",  # conservative default
                            "description": f"Learned from confirmed analysis",
                            "folder": "Learned",
                        })
                        added.append(col.name)
                break

            if added:
                self._write_json(module_path, data)

        if added:
            self.kb.reload()
        return added

    def learn_subject_area(
        self,
        module_name: str,
        subject_area_id: str,
        display_name: str,
        columns: list[AnalysisColumn],
    ) -> None:
        """Add an entirely new subject area to a module."""
        _, module_path = self._resolve_module_file(subject_area_id, module_name)
        lock = FileLock(str(module_path) + ".lock", timeout=10)

        with lock:
            data = self._read_json(module_path)

            # Check it doesn't already exist
            for sa in data.get("subject_areas", []):
                if sa["id"] == subject_area_id:
                    return  # already exists

            new_sa = {
                "id": subject_area_id,
                "display_name": display_name,
                "description": f"Learned from confirmed analysis",
                "columns": [
                    {
                        "name": c.name,
                        "display_name": c.display_name,
                        "data_type": "VARCHAR",
                        "description": "Learned from confirmed analysis",
                        "folder": "Learned",
                    }
                    for c in columns
                ],
                "common_filters": [],
                "related_subject_areas": [],
            }
            data.setdefault("subject_areas", []).append(new_sa)
            self._write_json(module_path, data)

        self.kb.reload()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _resolve_module_file(
        self, subject_area_id: str, module_name: str | None = None
    ) -> tuple[str, Path]:
        """Determine which module file a subject area belongs to."""
        if module_name is None:
            for prefix, mod in _PREFIX_TO_MODULE.items():
                if subject_area_id.startswith(prefix):
                    module_name = mod
                    break
            # Fallback heuristics
            if module_name is None:
                if "Pjf" in subject_area_id or "Gms" in subject_area_id:
                    module_name = "ppm"
                elif "Doo" in subject_area_id or "Inv" in subject_area_id or "Wie" in subject_area_id or "Cst" in subject_area_id:
                    module_name = "scm"
                elif "Prc" in subject_area_id:
                    module_name = "procurement"
                else:
                    module_name = "financials"  # default

        idx = self.kb.load_index()
        meta = idx.modules[module_name]
        return module_name, self.kb.kb_dir / meta.file

    @staticmethod
    def _read_json(path: Path) -> dict:
        with open(path) as f:
            return json.load(f)

    @staticmethod
    def _write_json(path: Path, data: dict) -> None:
        """Atomic write: write to tmp file then replace."""
        dir_path = path.parent
        fd, tmp_path = tempfile.mkstemp(dir=str(dir_path), suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=2)
                f.write("\n")
            os.replace(tmp_path, str(path))
        except Exception:
            # Clean up tmp file on failure
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
