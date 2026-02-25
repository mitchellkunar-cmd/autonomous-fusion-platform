"""Before/after comparison engine for validating Fusion state changes."""

from __future__ import annotations

import uuid
from datetime import datetime

from test_agent.fusion_client import FusionClient
from test_agent.schemas import ComparisonResult, Snapshot


class ComparisonEngine:
    """Captures Fusion state snapshots and compares before/after."""

    def __init__(self, client: FusionClient) -> None:
        self._client = client

    def take_snapshot(
        self,
        endpoints: list[str],
        description: str = "",
        params: dict[str, dict[str, str]] | None = None,
    ) -> Snapshot:
        """Take a snapshot of current Fusion state across multiple endpoints.

        Args:
            endpoints: List of REST API endpoints to query.
            description: Human-readable description of what we're snapshotting.
            params: Optional dict mapping endpoint -> query_params.
        """
        data: dict[str, list[dict]] = {}
        params = params or {}

        for endpoint in endpoints:
            ep_params = params.get(endpoint)
            items = self._client.get_items(endpoint, ep_params)
            data[endpoint] = items

        return Snapshot(
            snapshot_id=_generate_id(),
            description=description,
            endpoints_queried=list(endpoints),
            data=data,
        )

    def compare(self, before: Snapshot, after: Snapshot) -> ComparisonResult:
        """Compare two snapshots and report the delta.

        Args:
            before: Snapshot taken before a change.
            after: Snapshot taken after a change.

        Returns:
            ComparisonResult with added, removed, modified record counts.
        """
        all_endpoints = set(before.endpoints_queried) | set(after.endpoints_queried)
        added: dict[str, int] = {}
        removed: dict[str, int] = {}
        modified: dict[str, int] = {}
        details: list[str] = []
        side_effects: list[str] = []

        for endpoint in all_endpoints:
            before_items = before.data.get(endpoint, [])
            after_items = after.data.get(endpoint, [])

            before_keys = _extract_keys(before_items)
            after_keys = _extract_keys(after_items)

            new_keys = after_keys - before_keys
            gone_keys = before_keys - after_keys

            if new_keys:
                added[endpoint] = len(new_keys)
                details.append(f"{endpoint}: {len(new_keys)} record(s) added")

            if gone_keys:
                removed[endpoint] = len(gone_keys)
                details.append(f"{endpoint}: {len(gone_keys)} record(s) removed")

            # Check for modifications in common records
            common_keys = before_keys & after_keys
            before_map = _build_key_map(before_items)
            after_map = _build_key_map(after_items)

            mod_count = 0
            for key in common_keys:
                b_rec = before_map.get(key, {})
                a_rec = after_map.get(key, {})
                if b_rec != a_rec:
                    mod_count += 1

            if mod_count:
                modified[endpoint] = mod_count
                details.append(f"{endpoint}: {mod_count} record(s) modified")

            # Detect side effects — changes in endpoints not in the expected set
            if endpoint not in before.endpoints_queried and (new_keys or gone_keys):
                side_effects.append(
                    f"Unexpected changes in {endpoint}: "
                    f"+{len(new_keys)} -{len(gone_keys)}"
                )

        changes_detected = sum(added.values()) + sum(removed.values()) + sum(modified.values())

        return ComparisonResult(
            before_snapshot_id=before.snapshot_id,
            after_snapshot_id=after.snapshot_id,
            total_endpoints=len(all_endpoints),
            changes_detected=changes_detected,
            added_records=added,
            removed_records=removed,
            modified_records=modified,
            details=details,
            side_effects=side_effects,
        )


def _generate_id() -> str:
    return f"snap_{uuid.uuid4().hex[:12]}"


def _extract_keys(items: list[dict]) -> set[str]:
    """Extract a set of unique keys from records.

    Tries common Oracle Fusion primary key patterns.
    """
    keys: set[str] = set()
    for item in items:
        key = _get_record_key(item)
        if key:
            keys.add(key)
    return keys


def _get_record_key(record: dict) -> str:
    """Extract a unique key from a Fusion REST API record."""
    # Try common PK field patterns
    for pk_field in ("Id", "id", "RequestId", "OrganizationId", "SubinventoryId",
                     "ItemId", "TransactionId", "HeaderId", "LineId"):
        if pk_field in record:
            return str(record[pk_field])

    # Fallback: use all fields as a composite key
    return str(sorted(record.items()))


def _build_key_map(items: list[dict]) -> dict[str, dict]:
    """Build a dict mapping record key -> full record."""
    result: dict[str, dict] = {}
    for item in items:
        key = _get_record_key(item)
        if key:
            result[key] = item
    return result
