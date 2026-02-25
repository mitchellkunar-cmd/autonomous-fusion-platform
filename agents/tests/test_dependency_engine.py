"""Tests for the setup dependency engine."""

from __future__ import annotations

import pytest

from setup_agent.dependency_engine import DependencyEngine
from setup_agent.schemas import ResolvedTask, ResolverResult
from setup_agent.setup_knowledge_base import SetupKnowledgeBase


@pytest.fixture
def setup_kb() -> SetupKnowledgeBase:
    return SetupKnowledgeBase()


@pytest.fixture
def engine(setup_kb: SetupKnowledgeBase) -> DependencyEngine:
    return DependencyEngine(setup_kb)


def _make_resolved(tasks: list[dict], chain: list[str]) -> ResolverResult:
    resolved_tasks = [
        ResolvedTask(
            task_id=t["task_id"],
            task_name=t.get("task_name", t["task_id"]),
            module=t.get("module", "scm_inventory"),
            extracted_params=t.get("params", {}),
            reasoning="test",
        )
        for t in tasks
    ]
    return ResolverResult(
        tasks=resolved_tasks,
        dependency_chain=chain,
        confidence=0.9,
        reasoning="test",
    )


class TestDependencyEngine:

    def test_validate_all_deps_met(self, engine: DependencyEngine) -> None:
        resolved = _make_resolved(
            [{"task_id": "INV_ORG"}, {"task_id": "INV_SUBINV"}],
            ["INV_ORG", "INV_SUBINV"],
        )
        missing = engine.validate_dependencies(resolved)
        assert missing == []

    def test_validate_missing_dependency(self, engine: DependencyEngine) -> None:
        # INV_SUBINV depends on INV_ORG, but we didn't include it
        resolved = _make_resolved(
            [{"task_id": "INV_SUBINV"}],
            ["INV_SUBINV"],
        )
        missing = engine.validate_dependencies(resolved)
        assert "INV_ORG" in missing

    def test_validate_transitive_missing(self, engine: DependencyEngine) -> None:
        # INV_LOCATOR depends on INV_SUBINV which depends on INV_ORG
        resolved = _make_resolved(
            [{"task_id": "INV_LOCATOR"}],
            ["INV_LOCATOR"],
        )
        missing = engine.validate_dependencies(resolved)
        assert "INV_SUBINV" in missing

    def test_get_missing_prerequisites(self, engine: DependencyEngine) -> None:
        missing = engine.get_missing_prerequisites(["INV_LOCATOR"])
        assert "INV_ORG" in missing
        assert "INV_SUBINV" in missing

    def test_no_missing_when_complete(self, engine: DependencyEngine) -> None:
        missing = engine.get_missing_prerequisites(["INV_ORG", "INV_SUBINV", "INV_LOCATOR"])
        assert missing == []

    def test_build_execution_order_simple(self, engine: DependencyEngine) -> None:
        order = engine.build_execution_order(["INV_ORG", "INV_SUBINV"])
        assert order.index("INV_ORG") < order.index("INV_SUBINV")

    def test_build_execution_order_transitive(self, engine: DependencyEngine) -> None:
        order = engine.build_execution_order(["INV_LOCATOR"])
        # Should include all transitive deps
        assert "INV_ORG" in order
        assert "INV_SUBINV" in order
        assert "INV_LOCATOR" in order
        # Order must be correct
        assert order.index("INV_ORG") < order.index("INV_SUBINV")
        assert order.index("INV_SUBINV") < order.index("INV_LOCATOR")

    def test_build_execution_order_independent_tasks(self, engine: DependencyEngine) -> None:
        order = engine.build_execution_order(["INV_UOM", "INV_MATERIAL_STATUS"])
        # Both are independent (no deps), should both appear
        assert "INV_UOM" in order
        assert "INV_MATERIAL_STATUS" in order

    def test_suggest_prerequisites(self, engine: DependencyEngine) -> None:
        suggestions = engine.suggest_prerequisites("INV_LOCATOR")
        ids = [s["task_id"] for s in suggestions]
        assert "INV_ORG" in ids
        assert "INV_SUBINV" in ids

    def test_suggest_prerequisites_no_deps(self, engine: DependencyEngine) -> None:
        suggestions = engine.suggest_prerequisites("INV_UOM")
        assert suggestions == []

    def test_no_circular_dependencies(self, engine: DependencyEngine) -> None:
        cycles = engine.detect_circular_dependencies()
        assert cycles == [], f"Found circular dependencies: {cycles}"

    def test_cross_module_dependencies(self, engine: DependencyEngine) -> None:
        # CST_ORG depends on FIN_LEDGER (cross-module)
        order = engine.build_execution_order(["CST_ORG"])
        assert "FIN_LEDGER" in order
        assert order.index("FIN_LEDGER") < order.index("CST_ORG")
