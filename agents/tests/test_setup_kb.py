"""Tests for the setup knowledge base loader and queries."""

from __future__ import annotations

import pytest

from setup_agent.setup_knowledge_base import SetupKnowledgeBase


@pytest.fixture
def setup_kb() -> SetupKnowledgeBase:
    return SetupKnowledgeBase()


class TestSetupKBIntegrity:

    def test_index_loads(self, setup_kb: SetupKnowledgeBase) -> None:
        idx = setup_kb.load_index()
        assert idx.version == "1.0"
        assert len(idx.modules) >= 7

    def test_all_modules_load(self, setup_kb: SetupKnowledgeBase) -> None:
        idx = setup_kb.load_index()
        for module_name in idx.modules:
            mod = setup_kb.load_module(module_name)
            assert mod.module == module_name
            assert len(mod.tasks) > 0

    def test_no_duplicate_task_ids(self, setup_kb: SetupKnowledgeBase) -> None:
        ids = [t.task_id for t in setup_kb.get_all_tasks()]
        assert len(ids) == len(set(ids)), f"Duplicate task IDs: {[x for x in ids if ids.count(x) > 1]}"

    def test_all_tasks_have_required_params(self, setup_kb: SetupKnowledgeBase) -> None:
        for task in setup_kb.get_all_tasks():
            assert len(task.required_params) > 0 or task.http_method in ("PATCH", "GET"), (
                f"Task {task.task_id} has no required params and is not a PATCH/GET"
            )

    def test_all_tasks_have_rest_endpoint(self, setup_kb: SetupKnowledgeBase) -> None:
        for task in setup_kb.get_all_tasks():
            assert task.rest_endpoint.startswith("/fscmRestApi/") or task.rest_endpoint.startswith("/hcmRestApi/"), (
                f"Task {task.task_id} has invalid endpoint: {task.rest_endpoint}"
            )

    def test_all_tasks_have_valid_http_method(self, setup_kb: SetupKnowledgeBase) -> None:
        valid_methods = {"GET", "POST", "PUT", "PATCH", "DELETE"}
        for task in setup_kb.get_all_tasks():
            assert task.http_method in valid_methods, (
                f"Task {task.task_id} has invalid method: {task.http_method}"
            )

    def test_dependency_references_exist(self, setup_kb: SetupKnowledgeBase) -> None:
        all_ids = {t.task_id for t in setup_kb.get_all_tasks()}
        for task in setup_kb.get_all_tasks():
            for dep in task.dependencies:
                assert dep in all_ids, (
                    f"Task {task.task_id} depends on unknown task {dep}"
                )

    def test_valid_values_reference_known_params(self, setup_kb: SetupKnowledgeBase) -> None:
        for task in setup_kb.get_all_tasks():
            all_param_names = {p.name for p in task.required_params + task.optional_params}
            for field in task.valid_values:
                assert field in all_param_names, (
                    f"Task {task.task_id} valid_values references unknown param {field}"
                )

    def test_total_task_count(self, setup_kb: SetupKnowledgeBase) -> None:
        tasks = setup_kb.get_all_tasks()
        # SCM inventory (13) + SCM OM (10) + SCM purchasing (9) + SCM mfg (8) +
        # SCM costing (8) + SCM planning (8) + ERP financials (16) = 72
        assert len(tasks) >= 70


class TestSetupKBQueries:

    def test_find_task(self, setup_kb: SetupKnowledgeBase) -> None:
        task = setup_kb.find_task("INV_ORG")
        assert task is not None
        assert task.task_name == "Create Inventory Organization"

    def test_find_task_not_found(self, setup_kb: SetupKnowledgeBase) -> None:
        assert setup_kb.find_task("NONEXISTENT") is None

    def test_find_tasks_by_module(self, setup_kb: SetupKnowledgeBase) -> None:
        tasks = setup_kb.find_tasks_by_module("scm_inventory")
        assert len(tasks) >= 13
        ids = [t.task_id for t in tasks]
        assert "INV_ORG" in ids
        assert "INV_SUBINV" in ids

    def test_get_task_module(self, setup_kb: SetupKnowledgeBase) -> None:
        assert setup_kb.get_task_module("INV_ORG") == "scm_inventory"
        assert setup_kb.get_task_module("FIN_LEDGER") == "erp_financials"
        assert setup_kb.get_task_module("NONEXISTENT") is None

    def test_get_dependencies(self, setup_kb: SetupKnowledgeBase) -> None:
        deps = setup_kb.get_dependencies("INV_SUBINV")
        assert len(deps) == 1
        assert deps[0].task_id == "INV_ORG"

    def test_get_full_dependency_chain(self, setup_kb: SetupKnowledgeBase) -> None:
        chain = setup_kb.get_full_dependency_chain("INV_LOCATOR")
        # INV_LOCATOR depends on INV_SUBINV which depends on INV_ORG
        assert chain == ["INV_ORG", "INV_SUBINV", "INV_LOCATOR"]

    def test_get_task_summary(self, setup_kb: SetupKnowledgeBase) -> None:
        summary = setup_kb.get_task_summary()
        assert "INV_ORG" in summary
        assert "FIN_LEDGER" in summary
        assert len(summary) > 500

    def test_get_task_detail(self, setup_kb: SetupKnowledgeBase) -> None:
        detail = setup_kb.get_task_detail("INV_ORG")
        assert "OrganizationCode" in detail
        assert "OrganizationName" in detail
        assert "Required parameters" in detail

    def test_get_task_detail_not_found(self, setup_kb: SetupKnowledgeBase) -> None:
        detail = setup_kb.get_task_detail("NONEXISTENT")
        assert "not found" in detail

    def test_reload(self, setup_kb: SetupKnowledgeBase) -> None:
        setup_kb.load_index()
        setup_kb.reload()
        assert setup_kb._index is None
        assert len(setup_kb._modules) == 0
        idx = setup_kb.load_index()
        assert len(idx.modules) >= 7

    def test_unknown_module_raises(self, setup_kb: SetupKnowledgeBase) -> None:
        with pytest.raises(KeyError):
            setup_kb.load_module("nonexistent")
