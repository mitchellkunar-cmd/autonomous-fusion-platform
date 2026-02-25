"""Tests for the before/after comparison engine."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from test_agent.comparison_engine import ComparisonEngine
from test_agent.fusion_client import FusionClient
from test_agent.schemas import Snapshot


@pytest.fixture
def mock_fusion_client() -> MagicMock:
    return MagicMock(spec=FusionClient)


class TestComparisonEngine:

    def test_take_snapshot(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.get_items.return_value = [
            {"Id": 1, "Name": "Org1"},
            {"Id": 2, "Name": "Org2"},
        ]
        engine = ComparisonEngine(mock_fusion_client)
        snap = engine.take_snapshot(
            endpoints=["/fscmRestApi/resources/11.13.18.05/inventoryOrganizations"],
            description="Before test",
        )
        assert snap.snapshot_id.startswith("snap_")
        assert len(snap.data) == 1
        assert len(snap.data["/fscmRestApi/resources/11.13.18.05/inventoryOrganizations"]) == 2

    def test_compare_no_changes(self, mock_fusion_client: MagicMock) -> None:
        engine = ComparisonEngine(mock_fusion_client)
        ep = "/test"
        before = Snapshot(
            snapshot_id="before",
            description="before",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1, "Name": "A"}]},
        )
        after = Snapshot(
            snapshot_id="after",
            description="after",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1, "Name": "A"}]},
        )
        result = engine.compare(before, after)
        assert result.changes_detected == 0
        assert result.added_records == {}
        assert result.removed_records == {}

    def test_compare_added_records(self, mock_fusion_client: MagicMock) -> None:
        engine = ComparisonEngine(mock_fusion_client)
        ep = "/test"
        before = Snapshot(
            snapshot_id="before", description="before",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1, "Name": "A"}]},
        )
        after = Snapshot(
            snapshot_id="after", description="after",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1, "Name": "A"}, {"Id": 2, "Name": "B"}]},
        )
        result = engine.compare(before, after)
        assert result.added_records[ep] == 1
        assert result.changes_detected == 1

    def test_compare_removed_records(self, mock_fusion_client: MagicMock) -> None:
        engine = ComparisonEngine(mock_fusion_client)
        ep = "/test"
        before = Snapshot(
            snapshot_id="before", description="before",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1}, {"Id": 2}]},
        )
        after = Snapshot(
            snapshot_id="after", description="after",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1}]},
        )
        result = engine.compare(before, after)
        assert result.removed_records[ep] == 1

    def test_compare_modified_records(self, mock_fusion_client: MagicMock) -> None:
        engine = ComparisonEngine(mock_fusion_client)
        ep = "/test"
        before = Snapshot(
            snapshot_id="before", description="before",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1, "Name": "Old"}]},
        )
        after = Snapshot(
            snapshot_id="after", description="after",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1, "Name": "New"}]},
        )
        result = engine.compare(before, after)
        assert result.modified_records[ep] == 1

    def test_compare_details_populated(self, mock_fusion_client: MagicMock) -> None:
        engine = ComparisonEngine(mock_fusion_client)
        ep = "/test"
        before = Snapshot(
            snapshot_id="before", description="before",
            endpoints_queried=[ep],
            data={ep: []},
        )
        after = Snapshot(
            snapshot_id="after", description="after",
            endpoints_queried=[ep],
            data={ep: [{"Id": 1}]},
        )
        result = engine.compare(before, after)
        assert len(result.details) > 0
        assert "added" in result.details[0].lower()

    def test_compare_multiple_endpoints(self, mock_fusion_client: MagicMock) -> None:
        engine = ComparisonEngine(mock_fusion_client)
        ep1, ep2 = "/test1", "/test2"
        before = Snapshot(
            snapshot_id="before", description="before",
            endpoints_queried=[ep1, ep2],
            data={ep1: [{"Id": 1}], ep2: [{"Id": 10}]},
        )
        after = Snapshot(
            snapshot_id="after", description="after",
            endpoints_queried=[ep1, ep2],
            data={ep1: [{"Id": 1}, {"Id": 2}], ep2: [{"Id": 10}]},
        )
        result = engine.compare(before, after)
        assert result.total_endpoints == 2
        assert result.added_records.get(ep1) == 1
        assert ep2 not in result.added_records

    def test_snapshot_with_params(self, mock_fusion_client: MagicMock) -> None:
        mock_fusion_client.get_items.return_value = [{"Id": 1}]
        engine = ComparisonEngine(mock_fusion_client)
        snap = engine.take_snapshot(
            endpoints=["/test"],
            params={"/test": {"q": "Name='DAL'"}},
        )
        call_args = mock_fusion_client.get_items.call_args
        assert call_args[0][1] == {"q": "Name='DAL'"}
