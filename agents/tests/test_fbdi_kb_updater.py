"""Tests for the FBDI knowledge base updater."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.kb_updater import FbdiKBUpdater
from fbdi_agent.schemas import FbdiColumnDef, FbdiDataType, FbdiSheet


@pytest.fixture
def temp_fbdi_kb(tmp_path: Path) -> FbdiKnowledgeBase:
    src = Path(__file__).parent.parent / "knowledge_base" / "fbdi"
    dst = tmp_path / "fbdi"
    shutil.copytree(src, dst)
    return FbdiKnowledgeBase(kb_dir=dst)


@pytest.fixture
def updater(temp_fbdi_kb: FbdiKnowledgeBase) -> FbdiKBUpdater:
    return FbdiKBUpdater(temp_fbdi_kb)


class TestFbdiKBUpdater:

    def test_learn_new_columns(self, updater: FbdiKBUpdater, temp_fbdi_kb: FbdiKnowledgeBase) -> None:
        new_cols = [
            FbdiColumnDef(name="CustomField1", display_name="Custom Field 1", data_type=FbdiDataType.VARCHAR),
            FbdiColumnDef(name="CustomField2", display_name="Custom Field 2", data_type=FbdiDataType.NUMBER),
        ]
        added = updater.learn_columns(
            "InvTransactionsInterface", "InvTransactionsInterface", new_cols, "scm",
        )
        assert sorted(added) == ["CustomField1", "CustomField2"]

        # Verify in KB after reload
        col = temp_fbdi_kb.find_column("InvTransactionsInterface", "InvTransactionsInterface", "CustomField1")
        assert col is not None

    def test_learn_duplicate_columns_skipped(self, updater: FbdiKBUpdater) -> None:
        cols = [
            FbdiColumnDef(name="ItemNumber", display_name="Item Number", data_type=FbdiDataType.VARCHAR),
            FbdiColumnDef(name="NewCol", display_name="New Column", data_type=FbdiDataType.VARCHAR),
        ]
        added = updater.learn_columns(
            "InvTransactionsInterface", "InvTransactionsInterface", cols, "scm",
        )
        assert added == ["NewCol"]

    def test_learn_template(self, updater: FbdiKBUpdater, temp_fbdi_kb: FbdiKnowledgeBase) -> None:
        sheets = [
            FbdiSheet(
                sheet_name="NewTemplateSheet",
                description="Test sheet",
                columns=[
                    FbdiColumnDef(name="Col1", display_name="Column 1", data_type=FbdiDataType.VARCHAR, required=True),
                ],
                control_columns=["IMPORT_STATUS"],
            ),
        ]
        updater.learn_template("scm", "NewSCMTemplate", "New SCM Template", "A test template", sheets)

        tmpl = temp_fbdi_kb.find_template("NewSCMTemplate")
        assert tmpl is not None
        assert tmpl.display_name == "New SCM Template"
        assert len(tmpl.sheets) == 1
        assert len(tmpl.sheets[0].columns) == 1

    def test_learn_template_idempotent(self, updater: FbdiKBUpdater, temp_fbdi_kb: FbdiKnowledgeBase) -> None:
        sheets = [
            FbdiSheet(
                sheet_name="Sheet1",
                description="Test",
                columns=[FbdiColumnDef(name="X", display_name="X", data_type=FbdiDataType.VARCHAR)],
            ),
        ]
        # InvTransactionsInterface already exists — should not duplicate
        updater.learn_template("scm", "InvTransactionsInterface", "Inv Transactions", "Test", sheets)
        all_ids = [t.template_id for t in temp_fbdi_kb.get_all_templates()]
        assert all_ids.count("InvTransactionsInterface") == 1

    def test_atomic_write(self, updater: FbdiKBUpdater, temp_fbdi_kb: FbdiKnowledgeBase) -> None:
        """Verify the file is valid JSON after an update."""
        cols = [FbdiColumnDef(name="AtomicCol", display_name="Atomic Test", data_type=FbdiDataType.VARCHAR)]
        updater.learn_columns("InvTransactionsInterface", "InvTransactionsInterface", cols, "scm")

        file_path = temp_fbdi_kb.kb_dir / "scm.json"
        with open(file_path) as f:
            data = json.load(f)
        assert "templates" in data

    def test_guess_module(self) -> None:
        assert FbdiKBUpdater.guess_module("InvTransactionsInterface") == "scm"
        assert FbdiKBUpdater.guess_module("ApInvoicesInterface") == "financials"
        assert FbdiKBUpdater.guess_module("HcmWorkerImport") == "hcm"
        assert FbdiKBUpdater.guess_module("PjfProjectInterface") == "ppm"
        assert FbdiKBUpdater.guess_module("UnknownPrefix") is None
