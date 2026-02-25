"""Tests for the FBDI knowledge base loader and queries."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from fbdi_agent.fbdi_knowledge_base import FbdiKnowledgeBase
from fbdi_agent.schemas import FbdiDataType


@pytest.fixture
def fbdi_kb() -> FbdiKnowledgeBase:
    return FbdiKnowledgeBase()


class TestFbdiKBIntegrity:

    def test_index_loads(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        idx = fbdi_kb.load_index()
        assert idx.version == "1.0"
        assert len(idx.modules) >= 4

    def test_all_modules_load(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        idx = fbdi_kb.load_index()
        for module_name in idx.modules:
            mod = fbdi_kb.load_module(module_name)
            assert mod.module == module_name
            assert len(mod.templates) > 0

    def test_all_templates_have_sheets(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        for tmpl in fbdi_kb.get_all_templates():
            assert len(tmpl.sheets) > 0, f"Template {tmpl.template_id} has no sheets"

    def test_all_sheets_have_columns(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        for tmpl in fbdi_kb.get_all_templates():
            for sheet in tmpl.sheets:
                assert len(sheet.columns) > 0, (
                    f"Sheet {sheet.sheet_name} in {tmpl.template_id} has no columns"
                )

    def test_no_duplicate_template_ids(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        ids = [t.template_id for t in fbdi_kb.get_all_templates()]
        assert len(ids) == len(set(ids)), f"Duplicate template IDs: {[x for x in ids if ids.count(x) > 1]}"

    def test_no_duplicate_columns_in_sheet(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        for tmpl in fbdi_kb.get_all_templates():
            for sheet in tmpl.sheets:
                col_names = [c.name for c in sheet.columns]
                assert len(col_names) == len(set(col_names)), (
                    f"Duplicate columns in {tmpl.template_id}/{sheet.sheet_name}"
                )

    def test_valid_data_types(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        valid_types = {t.value for t in FbdiDataType}
        for tmpl in fbdi_kb.get_all_templates():
            for sheet in tmpl.sheets:
                for col in sheet.columns:
                    assert col.data_type.value in valid_types, (
                        f"Invalid data type {col.data_type} for {col.name} in {sheet.sheet_name}"
                    )

    def test_required_columns_exist_per_template(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        """Every template should have at least one required column."""
        for tmpl in fbdi_kb.get_all_templates():
            for sheet in tmpl.sheets:
                required = [c for c in sheet.columns if c.required]
                assert len(required) > 0, (
                    f"Sheet {sheet.sheet_name} in {tmpl.template_id} has no required columns"
                )

    def test_related_templates_exist(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        all_ids = {t.template_id for t in fbdi_kb.get_all_templates()}
        for tmpl in fbdi_kb.get_all_templates():
            for rel in tmpl.related_templates:
                assert rel in all_ids, (
                    f"Template {tmpl.template_id} references unknown related template {rel}"
                )


class TestFbdiKBQueries:

    def test_find_template(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        tmpl = fbdi_kb.find_template("InvTransactionsInterface")
        assert tmpl is not None
        assert tmpl.display_name == "Inventory Transactions Import"

    def test_find_template_not_found(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        assert fbdi_kb.find_template("NonExistentTemplate") is None

    def test_find_sheet(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        sheet = fbdi_kb.find_sheet("ApInvoicesInterface", "ApInvoiceLinesInterface")
        assert sheet is not None
        assert any(c.name == "Amount" for c in sheet.columns)

    def test_find_column(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        col = fbdi_kb.find_column("InvTransactionsInterface", "InvTransactionsInterface", "ItemNumber")
        assert col is not None
        assert col.required is True
        assert col.data_type == FbdiDataType.VARCHAR

    def test_get_required_columns(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        required = fbdi_kb.get_required_columns("GlInterface", "GlInterface")
        names = [c.name for c in required]
        assert "LedgerName" in names
        assert "AccountingDate" in names

    def test_get_template_summary(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        summary = fbdi_kb.get_template_summary()
        assert "InvTransactionsInterface" in summary
        assert "ApInvoicesInterface" in summary
        assert len(summary) > 100

    def test_get_template_detail(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        detail = fbdi_kb.get_template_detail("InvTransactionsInterface")
        assert "ItemNumber" in detail
        assert "REQUIRED" in detail
        assert "TransactionQuantity" in detail

    def test_get_template_detail_not_found(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        detail = fbdi_kb.get_template_detail("NonExistent")
        assert "not found" in detail

    def test_reload(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        fbdi_kb.load_index()
        fbdi_kb.reload()
        # After reload, cache is cleared
        assert fbdi_kb._index is None
        assert len(fbdi_kb._modules) == 0
        # But we can still load
        idx = fbdi_kb.load_index()
        assert len(idx.modules) >= 4

    def test_get_templates_for_module(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        scm = fbdi_kb.get_template_for_module("scm")
        assert len(scm) >= 8  # deep SCM coverage
        ids = [t.template_id for t in scm]
        assert "InvTransactionsInterface" in ids
        assert "EgpItemInterface" in ids

    def test_unknown_module_raises(self, fbdi_kb: FbdiKnowledgeBase) -> None:
        with pytest.raises(KeyError):
            fbdi_kb.load_module("nonexistent")
