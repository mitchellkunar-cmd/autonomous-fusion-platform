"""Fusion REST schema discovery via the ``/describe`` endpoint.

Every Fusion REST resource exposes a ``/describe`` sibling that returns
authoritative schema metadata (field names, types, supported actions, primary
keys). Calling describe is read-only and returns NO record values — it's pure
schema, safe to share with the LLM.

This module:
- Fetches and parses the describe response into a compact form usable by the LLM.
- Caches per-resource schemas in process memory (Fusion schemas are stable
  within a tenant + REST version, so a TTL of an hour is generous).
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, TypedDict

logger = logging.getLogger(__name__)


class FieldInfo(TypedDict):
    name: str
    type: str
    title: str
    description: str
    nullable: bool


class ResourceSchema(TypedDict):
    resource_path: str
    title: str
    primary_keys: list[str]
    fields: list[FieldInfo]
    sortable_fields: list[str]
    queryable_fields: list[str]
    field_names: list[str]  # convenience lookup


# In-memory cache: { resource_path: (schema, expires_at_epoch) }
_CACHE_TTL_SECONDS = 60 * 60  # 1 hour
_cache: dict[str, tuple[ResourceSchema, float]] = {}
_cache_lock = threading.Lock()


def get_cached(resource_path: str) -> ResourceSchema | None:
    """Return cached schema if present and not expired."""
    now = time.time()
    with _cache_lock:
        entry = _cache.get(resource_path)
        if entry is None:
            return None
        schema, expires = entry
        if expires < now:
            del _cache[resource_path]
            return None
        return schema


def put_cached(resource_path: str, schema: ResourceSchema) -> None:
    expires = time.time() + _CACHE_TTL_SECONDS
    with _cache_lock:
        _cache[resource_path] = (schema, expires)


def fetch_schema(fusion_client: Any, resource_path: str) -> ResourceSchema:
    """Fetch /<resource>/describe via the FusionClient and parse it.

    Raises whatever the client raises on transport errors (e.g. 404, 401).
    """
    cached = get_cached(resource_path)
    if cached is not None:
        logger.debug("describe cache hit: %s", resource_path)
        return cached

    describe_path = resource_path.rstrip("/") + "/describe"
    logger.info("describe fetch: %s", describe_path)
    raw = fusion_client.get(describe_path)

    schema = _parse_describe(resource_path, raw)
    put_cached(resource_path, schema)
    return schema


def _parse_describe(resource_path: str, raw: dict) -> ResourceSchema:
    """Walk the describe payload and produce a compact schema.

    Fusion's describe format puts the resource definition under
    ``Resources[<key>]`` where ``<key>`` is the resource's logical name.
    We pick the first key that has a ``properties`` dict.
    """
    resources = raw.get("Resources") if isinstance(raw, dict) else None

    properties: dict[str, dict] = {}
    title = ""
    primary_keys: list[str] = []

    if isinstance(resources, dict):
        for _key, definition in resources.items():
            if not isinstance(definition, dict):
                continue
            props = definition.get("properties")
            if isinstance(props, dict):
                properties = props
                title = str(definition.get("title", "")) or str(definition.get("titlePlural", ""))
                pk = definition.get("primaryKeys")
                if isinstance(pk, list):
                    primary_keys = [str(x) for x in pk if isinstance(x, (str, int))]
                break

    # Fallback: maybe the top-level itself has 'properties'
    if not properties and isinstance(raw, dict):
        top_props = raw.get("properties")
        if isinstance(top_props, dict):
            properties = top_props

    fields: list[FieldInfo] = []
    for name, prop in properties.items():
        if not isinstance(prop, dict):
            continue
        ftype = prop.get("type", "string")
        if isinstance(ftype, list):
            # Some describe shapes use ["string", "null"]
            non_null = [t for t in ftype if t != "null"]
            ftype = non_null[0] if non_null else "string"
        fields.append(
            FieldInfo(
                name=str(name),
                type=str(ftype),
                title=str(prop.get("title", "")),
                description=str(prop.get("description", ""))[:200],
                nullable=bool(prop.get("nullable", True)),
            )
        )

    field_names = [f["name"] for f in fields]
    # Heuristic: fields that look queryable/sortable. Fusion exposes this in
    # the discriminator metadata but it's resource-specific. For most resources
    # the safe default is "any scalar field is queryable + sortable" so we use
    # the full list as candidates.
    queryable = [f["name"] for f in fields if f["type"] in {"string", "integer", "number", "boolean"} or "date" in f["type"].lower()]

    return ResourceSchema(
        resource_path=resource_path,
        title=title,
        primary_keys=primary_keys,
        fields=fields,
        sortable_fields=queryable,
        queryable_fields=queryable,
        field_names=field_names,
    )


def compact_for_llm(schema: ResourceSchema, max_fields: int = 60) -> dict:
    """Return a small JSON-serializable summary suitable for the LLM tool result.

    Keeps field NAMES and TYPES (schema metadata, not data). Drops descriptions
    to save tokens unless they're particularly informative.
    """
    fields = schema["fields"][:max_fields]
    return {
        "resource_path": schema["resource_path"],
        "title": schema["title"],
        "primary_keys": schema["primary_keys"],
        "field_count": len(schema["fields"]),
        "fields": [{"name": f["name"], "type": f["type"]} for f in fields],
        "truncated": len(schema["fields"]) > max_fields,
        "filter_hint": (
            "Use q=Field=value for equality, q=Field>='2025-01-01' for dates, "
            "q=Field=value1 AND Field2=value2 for compound. String values are "
            "single-quoted; dates ISO 8601."
        ),
    }
