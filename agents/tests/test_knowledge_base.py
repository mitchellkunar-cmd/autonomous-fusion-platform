"""Tests for the knowledge base loader and data integrity."""

from __future__ import annotations

import re

import pytest

from knowledge_base import KnowledgeBase


class TestKBIntegrity:
    """Validate that all KB JSON files parse and contain well-formed data."""

    def test_all_modules_load(self, kb: KnowledgeBase) -> None:
        idx = kb.load_index()
        for module_name in idx.modules:
            mod = kb.load_module(module_name)
            assert mod.module == module_name

    def test_subject_areas_non_empty(self, kb: KnowledgeBase) -> None:
        for sa in kb.get_all_subject_areas():
            assert len(sa.columns) > 0, f"{sa.id} has no columns"

    def test_subject_area_ids_follow_oracle_pattern(self, kb: KnowledgeBase) -> None:
        pattern = re.compile(r"^oracle\.apps\.\w+\..*$")
        for sa in kb.get_all_subject_areas():
            assert pattern.match(sa.id), f"{sa.id} doesn't match oracle.apps.* pattern"

    def test_no_duplicate_subject_area_ids(self, kb: KnowledgeBase) -> None:
        ids = [sa.id for sa in kb.get_all_subject_areas()]
        assert len(ids) == len(set(ids)), f"Duplicate IDs: {[x for x in ids if ids.count(x) > 1]}"

    def test_no_duplicate_columns_within_subject_area(self, kb: KnowledgeBase) -> None:
        for sa in kb.get_all_subject_areas():
            col_names = [c.name for c in sa.columns]
            assert len(col_names) == len(set(col_names)), (
                f"Duplicate columns in {sa.id}: {[x for x in col_names if col_names.count(x) > 1]}"
            )

    def test_column_data_types_valid(self, kb: KnowledgeBase) -> None:
        valid_types = {"VARCHAR", "NUMBER", "DATE", "TIMESTAMP"}
        for sa in kb.get_all_subject_areas():
            for col in sa.columns:
                assert col.data_type.value in valid_types, (
                    f"Invalid type {col.data_type} for {sa.id}.{col.name}"
                )

    def test_index_module_count(self, kb: KnowledgeBase) -> None:
        idx = kb.load_index()
        assert len(idx.modules) == 6

    def test_total_subject_areas(self, kb: KnowledgeBase) -> None:
        all_sa = kb.get_all_subject_areas()
        assert len(all_sa) >= 25


class TestKBQueries:
    """Test the query methods on the KnowledgeBase."""

    def test_find_existing_subject_area(self, kb: KnowledgeBase) -> None:
        sa = kb.find_subject_area(
            "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM"
        )
        assert sa is not None
        assert "Invoice" in sa.display_name

    def test_find_nonexistent_subject_area(self, kb: KnowledgeBase) -> None:
        assert kb.find_subject_area("oracle.apps.nonexistent.FooAM") is None

    def test_find_existing_column(self, kb: KnowledgeBase) -> None:
        col = kb.find_column(
            "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "InvoiceAmount",
        )
        assert col is not None
        assert col.data_type.value == "NUMBER"

    def test_find_nonexistent_column(self, kb: KnowledgeBase) -> None:
        col = kb.find_column(
            "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
            "NonexistentColumn",
        )
        assert col is None

    def test_module_summary_not_empty(self, kb: KnowledgeBase) -> None:
        summary = kb.get_module_summary()
        assert len(summary) > 500
        assert "oracle.apps" in summary

    def test_reload(self, kb: KnowledgeBase) -> None:
        kb.load_index()
        kb.load_module("financials")
        kb.reload()
        # After reload, cache is cleared, re-load works
        idx = kb.load_index()
        assert "financials" in idx.modules
