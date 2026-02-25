"""Tests for the setup knowledge base updater."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from setup_agent.kb_updater import SetupKBUpdater
from setup_agent.schemas import ParamDef, SetupTask
from setup_agent.setup_knowledge_base import SetupKnowledgeBase


@pytest.fixture
def temp_setup_kb(tmp_path: Path) -> SetupKnowledgeBase:
    """Copy real KB files to a temp dir for safe mutation."""
    src = Path(__file__).parent.parent / "knowledge_base" / "setup"
    dst = tmp_path / "setup"
    shutil.copytree(src, dst)
    return SetupKnowledgeBase(kb_dir=dst)


class TestSetupKBUpdater:

    def test_learn_new_task(self, temp_setup_kb: SetupKnowledgeBase) -> None:
        updater = SetupKBUpdater(temp_setup_kb)
        new_task = SetupTask(
            task_id="INV_TEST_NEW",
            task_name="Test New Task",
            fsm_path="Test > Path",
            description="A test task",
            rest_endpoint="/fscmRestApi/resources/11.13.18.05/testNew",
            http_method="POST",
            required_params=[
                ParamDef(name="TestCode", type="string", description="Test code"),
            ],
            sequence_order=99,
        )
        added = updater.learn_task("scm_inventory", new_task)
        assert added is True

        # Verify it's now in the KB
        found = temp_setup_kb.find_task("INV_TEST_NEW")
        assert found is not None
        assert found.task_name == "Test New Task"

    def test_learn_duplicate_task_not_added(self, temp_setup_kb: SetupKnowledgeBase) -> None:
        updater = SetupKBUpdater(temp_setup_kb)
        # INV_ORG already exists
        existing = temp_setup_kb.find_task("INV_ORG")
        added = updater.learn_task("scm_inventory", existing)
        assert added is False

    def test_learn_params_adds_optional(self, temp_setup_kb: SetupKnowledgeBase) -> None:
        updater = SetupKBUpdater(temp_setup_kb)
        new_params = [
            ParamDef(name="NewCustomField", type="string", description="A new custom field"),
        ]
        added_names = updater.learn_params("INV_ORG", "scm_inventory", new_params)
        assert "NewCustomField" in added_names

        # Verify the file was updated
        task = temp_setup_kb.find_task("INV_ORG")
        opt_names = [p.name for p in task.optional_params]
        assert "NewCustomField" in opt_names

    def test_learn_params_skips_existing(self, temp_setup_kb: SetupKnowledgeBase) -> None:
        updater = SetupKBUpdater(temp_setup_kb)
        # OrganizationCode is already a required param
        new_params = [
            ParamDef(name="OrganizationCode", type="string", description="Already exists"),
        ]
        added_names = updater.learn_params("INV_ORG", "scm_inventory", new_params)
        assert added_names == []

    def test_learn_params_unknown_task(self, temp_setup_kb: SetupKnowledgeBase) -> None:
        updater = SetupKBUpdater(temp_setup_kb)
        new_params = [
            ParamDef(name="Foo", type="string", description="Bar"),
        ]
        added_names = updater.learn_params("NONEXISTENT", "scm_inventory", new_params)
        assert added_names == []

    def test_learn_task_unknown_module_raises(self, temp_setup_kb: SetupKnowledgeBase) -> None:
        updater = SetupKBUpdater(temp_setup_kb)
        new_task = SetupTask(
            task_id="TEST_X",
            task_name="X",
            fsm_path="X",
            description="X",
            rest_endpoint="/fscmRestApi/resources/11.13.18.05/x",
            http_method="POST",
            required_params=[ParamDef(name="X", type="string", description="X")],
            sequence_order=99,
        )
        with pytest.raises(KeyError, match="Unknown module"):
            updater.learn_task("nonexistent_module", new_task)

    def test_file_written_atomically(self, temp_setup_kb: SetupKnowledgeBase) -> None:
        """Verify the JSON file is valid after an update (atomic write)."""
        updater = SetupKBUpdater(temp_setup_kb)
        new_task = SetupTask(
            task_id="INV_ATOMIC_TEST",
            task_name="Atomic Test",
            fsm_path="Test",
            description="Test atomic write",
            rest_endpoint="/fscmRestApi/resources/11.13.18.05/atomicTest",
            http_method="POST",
            required_params=[ParamDef(name="Code", type="string", description="Code")],
            sequence_order=98,
        )
        updater.learn_task("scm_inventory", new_task)

        # Read the raw file and verify it's valid JSON
        idx = temp_setup_kb.load_index()
        file_path = temp_setup_kb.kb_dir / idx.modules["scm_inventory"].file
        with open(file_path) as f:
            data = json.load(f)
        task_ids = [t["task_id"] for t in data["tasks"]]
        assert "INV_ATOMIC_TEST" in task_ids
