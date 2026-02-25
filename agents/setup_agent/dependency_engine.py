"""Dependency engine for setup task sequencing and prerequisite validation."""

from __future__ import annotations

from setup_agent.schemas import ResolvedTask, ResolverResult
from setup_agent.setup_knowledge_base import SetupKnowledgeBase


class DependencyEngine:
    """Validates and resolves dependencies between setup tasks."""

    def __init__(self, kb: SetupKnowledgeBase) -> None:
        self._kb = kb

    def validate_dependencies(self, resolved: ResolverResult) -> list[str]:
        """Check if all dependencies are satisfied in the resolved task list.

        Returns list of missing dependency task_ids.
        """
        requested_ids = {t.task_id for t in resolved.tasks}
        missing: list[str] = []

        for task in resolved.tasks:
            kb_task = self._kb.find_task(task.task_id)
            if kb_task is None:
                continue
            for dep_id in kb_task.dependencies:
                if dep_id not in requested_ids:
                    missing.append(dep_id)

        return sorted(set(missing))

    def get_missing_prerequisites(self, task_ids: list[str]) -> list[str]:
        """Given a list of task_ids, return any prerequisite tasks not in the list."""
        id_set = set(task_ids)
        missing: list[str] = []

        for tid in task_ids:
            chain = self._kb.get_full_dependency_chain(tid)
            for dep_id in chain:
                if dep_id not in id_set and dep_id != tid:
                    missing.append(dep_id)

        return sorted(set(missing))

    def build_execution_order(self, task_ids: list[str]) -> list[str]:
        """Build a topologically sorted execution order for the given tasks.

        Includes all transitive dependencies even if not in the original list.
        """
        all_ids: set[str] = set()
        for tid in task_ids:
            chain = self._kb.get_full_dependency_chain(tid)
            all_ids.update(chain)

        # Topological sort using KB dependency info
        visited: set[str] = set()
        order: list[str] = []

        def _visit(tid: str) -> None:
            if tid in visited:
                return
            visited.add(tid)
            task = self._kb.find_task(tid)
            if task is None:
                order.append(tid)
                return
            for dep_id in task.dependencies:
                if dep_id in all_ids:
                    _visit(dep_id)
            order.append(tid)

        for tid in sorted(all_ids):
            _visit(tid)

        return order

    def suggest_prerequisites(self, task_id: str) -> list[dict[str, str]]:
        """Suggest prerequisite tasks that must be configured first.

        Returns list of dicts with task_id, task_name, description.
        """
        chain = self._kb.get_full_dependency_chain(task_id)
        suggestions: list[dict[str, str]] = []
        for dep_id in chain:
            if dep_id == task_id:
                continue
            dep_task = self._kb.find_task(dep_id)
            if dep_task is not None:
                suggestions.append({
                    "task_id": dep_task.task_id,
                    "task_name": dep_task.task_name,
                    "description": dep_task.description,
                })
        return suggestions

    def detect_circular_dependencies(self) -> list[list[str]]:
        """Detect any circular dependencies in the KB. Returns list of cycles."""
        all_tasks = self._kb.get_all_tasks()
        task_deps = {t.task_id: t.dependencies for t in all_tasks}

        # DFS-based cycle detection
        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {tid: WHITE for tid in task_deps}
        cycles: list[list[str]] = []
        path: list[str] = []

        def _dfs(tid: str) -> None:
            color[tid] = GRAY
            path.append(tid)
            for dep_id in task_deps.get(tid, []):
                if dep_id not in color:
                    continue
                if color[dep_id] == GRAY:
                    # Found a cycle
                    cycle_start = path.index(dep_id)
                    cycles.append(path[cycle_start:] + [dep_id])
                elif color[dep_id] == WHITE:
                    _dfs(dep_id)
            path.pop()
            color[tid] = BLACK

        for tid in task_deps:
            if color[tid] == WHITE:
                _dfs(tid)

        return cycles
