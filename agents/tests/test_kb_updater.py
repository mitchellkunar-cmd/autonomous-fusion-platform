"""Tests for the knowledge base updater."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from knowledge_base import KnowledgeBase
from otbi_agent.kb_updater import KBUpdater
from otbi_agent.schemas import AnalysisColumn


@pytest.fixture
def updater(temp_kb: KnowledgeBase) -> KBUpdater:
    return KBUpdater(temp_kb)


class TestKBUpdater:

    def test_learn_new_columns(self, updater: KBUpdater, temp_kb: KnowledgeBase) -> None:
        sa_id = "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM"
        new_cols = [
            AnalysisColumn(name="NewColumn1", display_name="New Column 1"),
            AnalysisColumn(name="NewColumn2", display_name="New Column 2"),
        ]
        added = updater.learn_columns(sa_id, new_cols, "financials")
        assert sorted(added) == ["NewColumn1", "NewColumn2"]

        # Verify they're in the KB after reload
        col = temp_kb.find_column(sa_id, "NewColumn1")
        assert col is not None
        assert col.folder == "Learned"

    def test_learn_duplicate_columns_skipped(
        self, updater: KBUpdater, temp_kb: KnowledgeBase
    ) -> None:
        sa_id = "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM"
        # InvoiceNumber already exists
        cols = [
            AnalysisColumn(name="InvoiceNumber", display_name="Invoice Number"),
            AnalysisColumn(name="BrandNewCol", display_name="Brand New"),
        ]
        added = updater.learn_columns(sa_id, cols, "financials")
        assert added == ["BrandNewCol"]

    def test_learn_subject_area(self, updater: KBUpdater, temp_kb: KnowledgeBase) -> None:
        new_sa_id = "oracle.apps.fscm.model.analytics.applicationModule.FinNewAM"
        cols = [
            AnalysisColumn(name="Col1", display_name="Column 1"),
        ]
        updater.learn_subject_area("financials", new_sa_id, "New Subject Area", cols)

        sa = temp_kb.find_subject_area(new_sa_id)
        assert sa is not None
        assert sa.display_name == "New Subject Area"
        assert len(sa.columns) == 1

    def test_learn_subject_area_idempotent(
        self, updater: KBUpdater, temp_kb: KnowledgeBase
    ) -> None:
        sa_id = "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM"
        cols = [AnalysisColumn(name="X", display_name="X")]
        # This SA already exists — should not duplicate
        updater.learn_subject_area("financials", sa_id, "AP Invoices", cols)

        all_ids = [sa.id for sa in temp_kb.get_all_subject_areas()]
        assert all_ids.count(sa_id) == 1

    def test_atomic_write(self, updater: KBUpdater, temp_kb: KnowledgeBase) -> None:
        """Verify the file is valid JSON after an update (atomic write)."""
        sa_id = "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM"
        cols = [AnalysisColumn(name="AtomicTestCol", display_name="Atomic Test")]
        updater.learn_columns(sa_id, cols, "financials")

        # Read the raw file and verify it's valid JSON
        file_path = temp_kb.kb_dir / "modules" / "financials.json"
        with open(file_path) as f:
            data = json.load(f)
        assert "subject_areas" in data
