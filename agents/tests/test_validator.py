"""Tests for the analysis validator."""

from __future__ import annotations

import pytest

from knowledge_base import KnowledgeBase
from otbi_agent.schemas import (
    AnalysisColumn,
    AnalysisDefinition,
    AnalysisFilter,
    AnalysisSort,
    FilterOperator,
    SortDirection,
)
from otbi_agent.validator import Validator


@pytest.fixture
def validator(kb: KnowledgeBase) -> Validator:
    return Validator(kb)


def _make_analysis(**overrides) -> AnalysisDefinition:
    defaults = {
        "subject_area": "oracle.apps.fscm.model.analytics.applicationModule.FinApInvoiceAM",
        "subject_area_display_name": "AP Invoices - Transactions",
        "columns": [
            AnalysisColumn(name="InvoiceNumber", display_name="Invoice Number"),
            AnalysisColumn(name="InvoiceAmount", display_name="Invoice Amount"),
        ],
        "filters": [
            AnalysisFilter(column="PaymentStatusFlag", operator=FilterOperator.EQ, values=["N"]),
        ],
        "sorting": [AnalysisSort(column="InvoiceAmount", direction=SortDirection.DESC)],
        "grouping": [],
        "description": "Test analysis",
    }
    defaults.update(overrides)
    return AnalysisDefinition(**defaults)


class TestValidator:

    def test_valid_analysis_no_warnings(self, validator: Validator) -> None:
        analysis = _make_analysis()
        result = validator.validate(analysis)
        assert result.valid
        assert result.warnings == []
        assert result.unknown_columns == []
        assert not result.unknown_subject_area

    def test_unknown_subject_area_warns(self, validator: Validator) -> None:
        analysis = _make_analysis(
            subject_area="oracle.apps.fscm.model.analytics.applicationModule.FakeAM",
            columns=[AnalysisColumn(name="Col1", display_name="Col 1")],
            filters=[],
            sorting=[],
        )
        result = validator.validate(analysis)
        assert not result.valid
        assert result.unknown_subject_area
        assert any("not found in knowledge base" in w for w in result.warnings)

    def test_unknown_column_warns(self, validator: Validator) -> None:
        analysis = _make_analysis(
            columns=[
                AnalysisColumn(name="InvoiceNumber", display_name="Invoice Number"),
                AnalysisColumn(name="FakeColumn", display_name="Fake"),
            ],
        )
        result = validator.validate(analysis)
        assert not result.valid
        assert "FakeColumn" in result.unknown_columns
        assert any("FakeColumn" in w for w in result.warnings)

    def test_unknown_filter_column_warns(self, validator: Validator) -> None:
        analysis = _make_analysis(
            filters=[
                AnalysisFilter(column="FakeFilterCol", operator=FilterOperator.EQ, values=["X"]),
            ],
        )
        result = validator.validate(analysis)
        assert "FakeFilterCol" in result.unknown_columns

    def test_unknown_sort_column_warns(self, validator: Validator) -> None:
        analysis = _make_analysis(
            sorting=[AnalysisSort(column="FakeSortCol", direction=SortDirection.ASC)],
        )
        result = validator.validate(analysis)
        assert "FakeSortCol" in result.unknown_columns

    def test_between_filter_wrong_value_count(self, validator: Validator) -> None:
        analysis = _make_analysis(
            filters=[
                AnalysisFilter(
                    column="InvoiceDate",
                    operator=FilterOperator.BETWEEN,
                    values=["2024-01-01"],  # needs 2 values
                ),
            ],
        )
        result = validator.validate(analysis)
        assert any("BETWEEN" in w and "2 values" in w for w in result.warnings)

    def test_is_null_with_values_warns(self, validator: Validator) -> None:
        analysis = _make_analysis(
            filters=[
                AnalysisFilter(
                    column="InvoiceAmount",
                    operator=FilterOperator.IS_NULL,
                    values=["something"],
                ),
            ],
        )
        result = validator.validate(analysis)
        assert any("IS NULL" in w for w in result.warnings)

    def test_all_known_columns_valid(self, validator: Validator) -> None:
        """An analysis using only known columns passes validation."""
        analysis = _make_analysis(
            columns=[
                AnalysisColumn(name="VendorName", display_name="Supplier"),
                AnalysisColumn(name="InvoiceAmount", display_name="Amount"),
                AnalysisColumn(name="InvoiceDate", display_name="Date"),
            ],
            filters=[
                AnalysisFilter(
                    column="InvoiceDate",
                    operator=FilterOperator.BETWEEN,
                    values=["2024-01-01", "2024-12-31"],
                ),
            ],
        )
        result = validator.validate(analysis)
        assert result.valid
        assert result.unknown_columns == []
