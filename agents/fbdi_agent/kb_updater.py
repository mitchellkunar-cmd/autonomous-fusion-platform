"""Learn new FBDI templates and columns from confirmed imports."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from filelock import FileLock

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.schemas import FbdiColumnDef, FbdiDataType, FbdiSheet, FbdiTemplate


# Module prefix → module name mapping
_MODULE_PREFIXES = {
    "Fin": "financials",
    "Ap": "financials",
    "Ar": "financials",
    "Gl": "financials",
    "Fa": "financials",
    "Inv": "scm",
    "Egp": "scm",
    "Doo": "scm",
    "Por": "scm",
    "Wie": "scm",
    "Cst": "scm",
    "Wsh": "scm",
    "Hcm": "hcm",
    "Hrc": "hcm",
    "Anc": "hcm",
    "Hrm": "hcm",
    "Pjf": "ppm",
    "Gms": "ppm",
}


class FbdiKBUpdater:
    """Updates the FBDI knowledge base with newly discovered templates and columns."""

    def __init__(self, kb: FbdiKnowledgeBase) -> None:
        self._kb = kb

    def learn_columns(
        self,
        template_id: str,
        sheet_name: str,
        new_columns: list[FbdiColumnDef],
        module: str,
    ) -> list[str]:
        """Add unknown columns to an existing sheet. Returns list of column names added."""
        sheet = self._kb.find_sheet(template_id, sheet_name)
        if sheet is None:
            return []

        existing = {col.name for col in sheet.columns}
        to_add = [col for col in new_columns if col.name not in existing]
        if not to_add:
            return []

        file_path = self._module_file(module)
        lock = FileLock(str(file_path) + ".lock")
        with lock:
            data = self._read_json(file_path)
            for tmpl_data in data.get("templates", []):
                if tmpl_data.get("template_id") != template_id:
                    continue
                for sheet_data in tmpl_data.get("sheets", []):
                    if sheet_data.get("sheet_name") != sheet_name:
                        continue
                    for col in to_add:
                        sheet_data["columns"].append({
                            "name": col.name,
                            "display_name": col.display_name,
                            "data_type": col.data_type.value,
                            "required": False,
                            "description": f"Learned column: {col.description or col.display_name}",
                        })
            self._write_json(file_path, data)

        self._kb.reload()
        return [col.name for col in to_add]

    def learn_template(
        self,
        module: str,
        template_id: str,
        display_name: str,
        description: str,
        sheets: list[FbdiSheet],
    ) -> None:
        """Add a new FBDI template to the knowledge base."""
        existing = self._kb.find_template(template_id)
        if existing is not None:
            return

        file_path = self._module_file(module)
        lock = FileLock(str(file_path) + ".lock")
        with lock:
            data = self._read_json(file_path)
            new_tmpl = {
                "template_id": template_id,
                "display_name": display_name,
                "description": description,
                "interface_table": f"{template_id.upper()}_INTERFACE",
                "sheets": [
                    {
                        "sheet_name": s.sheet_name,
                        "description": s.description,
                        "columns": [
                            {
                                "name": c.name,
                                "display_name": c.display_name,
                                "data_type": c.data_type.value,
                                "required": c.required,
                                "description": c.description,
                            }
                            for c in s.columns
                        ],
                        "control_columns": s.control_columns,
                    }
                    for s in sheets
                ],
                "related_templates": [],
                "common_defaults": {},
            }
            data.setdefault("templates", []).append(new_tmpl)
            self._write_json(file_path, data)

        self._kb.reload()

    def _module_file(self, module: str) -> Path:
        idx = self._kb.load_index()
        if module not in idx.modules:
            raise KeyError(f"Unknown module: {module}")
        return self._kb.kb_dir / idx.modules[module].file

    @staticmethod
    def guess_module(template_id: str) -> str | None:
        """Guess the module from a template ID prefix."""
        for prefix, module in _MODULE_PREFIXES.items():
            if template_id.startswith(prefix):
                return module
        return None

    @staticmethod
    def _read_json(path: Path) -> dict:
        with open(path) as f:
            return json.load(f)

    @staticmethod
    def _write_json(path: Path, data: dict) -> None:
        """Atomic write: write to temp file then replace."""
        dir_path = path.parent
        fd, tmp_path = tempfile.mkstemp(dir=str(dir_path), suffix=".json.tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=2)
                f.write("\n")
            os.replace(tmp_path, str(path))
        except Exception:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise
