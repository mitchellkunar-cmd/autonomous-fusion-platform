"""Learn new setup tasks from confirmed configurations."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from filelock import FileLock

from setup_agent.schemas import ParamDef, SetupTask
from setup_agent.setup_knowledge_base import SetupKnowledgeBase


class SetupKBUpdater:
    """Updates the setup knowledge base with newly discovered tasks."""

    def __init__(self, kb: SetupKnowledgeBase) -> None:
        self._kb = kb

    def learn_task(self, module: str, task: SetupTask) -> bool:
        """Add a new setup task to the knowledge base. Returns True if added."""
        existing = self._kb.find_task(task.task_id)
        if existing is not None:
            return False

        file_path = self._module_file(module)
        lock = FileLock(str(file_path) + ".lock")
        with lock:
            data = self._read_json(file_path)
            data.setdefault("tasks", []).append(task.model_dump())
            self._write_json(file_path, data)

        self._kb.reload()
        return True

    def learn_params(
        self,
        task_id: str,
        module: str,
        new_params: list[ParamDef],
    ) -> list[str]:
        """Add new optional parameters to an existing task. Returns names added."""
        kb_task = self._kb.find_task(task_id)
        if kb_task is None:
            return []

        existing = {p.name for p in kb_task.required_params + kb_task.optional_params}
        to_add = [p for p in new_params if p.name not in existing]
        if not to_add:
            return []

        file_path = self._module_file(module)
        lock = FileLock(str(file_path) + ".lock")
        with lock:
            data = self._read_json(file_path)
            for task_data in data.get("tasks", []):
                if task_data.get("task_id") != task_id:
                    continue
                for param in to_add:
                    task_data.setdefault("optional_params", []).append({
                        "name": param.name,
                        "type": param.type,
                        "description": f"Learned parameter: {param.description}",
                    })
            self._write_json(file_path, data)

        self._kb.reload()
        return [p.name for p in to_add]

    def _module_file(self, module: str) -> Path:
        idx = self._kb.load_index()
        if module not in idx.modules:
            raise KeyError(f"Unknown module: {module}")
        return self._kb.kb_dir / idx.modules[module].file

    @staticmethod
    def _read_json(path: Path) -> dict:
        with open(path) as f:
            return json.load(f)

    @staticmethod
    def _write_json(path: Path, data: dict) -> None:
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
