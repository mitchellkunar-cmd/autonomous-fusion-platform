"""Load and query the Oracle Fusion setup task knowledge base."""

from __future__ import annotations

import json
from pathlib import Path

from setup_agent.schemas import (
    SetupKBIndex,
    SetupModuleData,
    SetupTask,
)


class SetupKnowledgeBase:
    """Loads setup task metadata from JSON files on disk."""

    def __init__(self, kb_dir: Path | None = None) -> None:
        self.kb_dir = kb_dir or Path(__file__).parent.parent / "knowledge_base" / "setup"
        self._index: SetupKBIndex | None = None
        self._modules: dict[str, SetupModuleData] = {}

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load_index(self) -> SetupKBIndex:
        if self._index is None:
            with open(self.kb_dir / "index.json") as f:
                self._index = SetupKBIndex.model_validate(json.load(f))
        return self._index

    def load_module(self, module_name: str) -> SetupModuleData:
        if module_name not in self._modules:
            idx = self.load_index()
            if module_name not in idx.modules:
                raise KeyError(f"Unknown setup module: {module_name}")
            module_path = self.kb_dir / idx.modules[module_name].file
            with open(module_path) as f:
                self._modules[module_name] = SetupModuleData.model_validate(json.load(f))
        return self._modules[module_name]

    def reload(self) -> None:
        self._index = None
        self._modules.clear()

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_all_tasks(self) -> list[SetupTask]:
        idx = self.load_index()
        result: list[SetupTask] = []
        for module_name in idx.modules:
            mod = self.load_module(module_name)
            result.extend(mod.tasks)
        return result

    def find_task(self, task_id: str) -> SetupTask | None:
        for task in self.get_all_tasks():
            if task.task_id == task_id:
                return task
        return None

    def find_tasks_by_module(self, module_name: str) -> list[SetupTask]:
        try:
            mod = self.load_module(module_name)
            return mod.tasks
        except KeyError:
            return []

    def get_task_module(self, task_id: str) -> str | None:
        """Return the module name that contains a given task."""
        idx = self.load_index()
        for module_name in idx.modules:
            mod = self.load_module(module_name)
            for task in mod.tasks:
                if task.task_id == task_id:
                    return module_name
        return None

    def get_dependencies(self, task_id: str) -> list[SetupTask]:
        """Return the direct dependency tasks for a given task."""
        task = self.find_task(task_id)
        if task is None:
            return []
        deps: list[SetupTask] = []
        for dep_id in task.dependencies:
            dep = self.find_task(dep_id)
            if dep is not None:
                deps.append(dep)
        return deps

    def get_full_dependency_chain(self, task_id: str) -> list[str]:
        """Return all transitive dependencies in execution order (topological sort)."""
        visited: set[str] = set()
        order: list[str] = []

        def _visit(tid: str) -> None:
            if tid in visited:
                return
            visited.add(tid)
            task = self.find_task(tid)
            if task is None:
                return
            for dep_id in task.dependencies:
                _visit(dep_id)
            order.append(tid)

        _visit(task_id)
        return order

    # ------------------------------------------------------------------
    # Prompt helpers
    # ------------------------------------------------------------------

    def get_task_summary(self) -> str:
        """Compact text summary of every module and task for LLM prompts."""
        idx = self.load_index()
        parts: list[str] = []
        for module_name, meta in idx.modules.items():
            mod = self.load_module(module_name)
            parts.append(f"## {meta.display_name} ({module_name})")
            for task in sorted(mod.tasks, key=lambda t: t.sequence_order):
                deps = f" [depends: {', '.join(task.dependencies)}]" if task.dependencies else ""
                parts.append(f"- {task.task_id}: {task.task_name}{deps}")
                parts.append(f"  {task.description}")
            parts.append("")
        return "\n".join(parts)

    def get_task_detail(self, task_id: str) -> str:
        """Detailed info for a specific task, for LLM prompts."""
        task = self.find_task(task_id)
        if task is None:
            return f"Task {task_id} not found."
        parts: list[str] = [
            f"# {task.task_name} ({task.task_id})",
            f"FSM Path: {task.fsm_path}",
            f"Description: {task.description}",
            f"REST: {task.http_method} {task.rest_endpoint}",
            "",
            "Required parameters:",
        ]
        for p in task.required_params:
            parts.append(f"  - {p.name} ({p.type}): {p.description}")
        if task.optional_params:
            parts.append("Optional parameters:")
            for p in task.optional_params:
                default = f" [default: {p.default}]" if p.default is not None else ""
                parts.append(f"  - {p.name} ({p.type}): {p.description}{default}")
        if task.valid_values:
            parts.append("Valid values:")
            for field, vals in task.valid_values.items():
                parts.append(f"  - {field}: {vals}")
        if task.dependencies:
            parts.append(f"Dependencies: {', '.join(task.dependencies)}")
        return "\n".join(parts)
