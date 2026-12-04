"""Query agent — pulls data from Oracle Fusion via natural language.

NL prompt → Claude tool-use loop → FusionClient.get_items → flattened tabular
result for dashboard preview. The full result is also exportable as an Excel
workbook via ``GET /v1/agents/query/{job_id}/excel.xlsx``.
"""

from __future__ import annotations

import io
import json
import logging
import re
import threading
import traceback
from typing import Any

_FUSION_PATH_RE = re.compile(
    r"^/(?:fscm|hcm|crm|salesApi)RestApi/resources/\d{2}\.\d{2}\.\d{2}\.\d{2}/[A-Za-z][A-Za-z0-9_]*(?:/.*)?$"
)


def _coerce_param_value(v: Any) -> str:
    """Fusion REST query params must be strings. Coerce numbers/bools, refuse complex types."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float, str)):
        return str(v)
    # Lists/dicts/None — flatten conservatively
    if v is None:
        return ""
    return json.dumps(v, default=str)


# ---------------------------------------------------------------------------
# Deterministic column projection
# ---------------------------------------------------------------------------

# Phrases that introduce a list of requested columns. The capture group must
# contain the comma/and-separated list. We bound the match at sentence end
# or at common Fusion qualifiers ("sort", "order", "filter", "where", "in").
_PROJECTION_PATTERNS = [
    re.compile(r"return\s+only\s+(.+?)(?:\.|$|;|\s+(?:sort|order|filter|where|in\s+the))", re.IGNORECASE),
    re.compile(r"show(?:\s+me)?\s+only\s+(.+?)(?:\.|$|;|\s+(?:sort|order|filter|where|in\s+the))", re.IGNORECASE),
    re.compile(r"include\s+only\s+(.+?)(?:\.|$|;|\s+(?:sort|order|filter|where|in\s+the))", re.IGNORECASE),
    re.compile(r"with\s+(?:only\s+)?(?:columns?|fields?)\s+(.+?)(?:\.|$|;)", re.IGNORECASE),
    re.compile(r"return\s+([a-z][\w\s,]+?\s+(?:and\s+)?\w+[\w\s]*?)(?:\.|$|;|\s+(?:sort|order|filter|where|in\s+the))", re.IGNORECASE),
]


def _parse_requested_columns(instruction: str) -> list[str] | None:
    """Pull a user-stated column allowlist out of the natural-language prompt.

    Returns a list of phrase tokens (e.g., ['organization code', 'organization name']),
    or ``None`` if the prompt doesn't appear to request a specific projection.
    """
    for pat in _PROJECTION_PATTERNS:
        m = pat.search(instruction)
        if not m:
            continue
        phrase = m.group(1).strip()
        # Split on commas (possibly followed by "and") OR a bare "and" between words.
        # Handles "A, B, and C" as well as "A, B and C" and "A and B".
        parts = re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", phrase)
        cols = [p.strip().strip(".") for p in parts if p.strip()]
        # Sanity check — bail if any token looks too long to be a column name
        if cols and all(len(c) <= 60 for c in cols):
            return cols
    return None


def _normalize_field(name: str) -> str:
    """Collapse case + whitespace + underscores for fuzzy matching."""
    return re.sub(r"[\s_]+", "", name.lower())


def _apply_column_projection(
    instruction: str,
    columns: list[str],
    rows: list[dict[str, Any]],
) -> tuple[list[str], list[dict[str, Any]], list[str] | None, list[str]]:
    """If the prompt requested specific columns, project rows to that subset.

    Returns: (columns, rows, requested_phrases, kept_columns).
    - requested_phrases: what we extracted from the prompt (None if no projection requested)
    - kept_columns: which actual fields matched (empty if no match — projection is then skipped)
    """
    requested = _parse_requested_columns(instruction)
    if not requested:
        return columns, rows, None, columns

    req_norm = {_normalize_field(r) for r in requested}
    # Match each available column against the normalized request set.
    # For dotted (flattened) names, match the full name OR the last segment.
    kept: list[str] = []
    for field in columns:
        norm_full = _normalize_field(field)
        norm_last = _normalize_field(field.rsplit(".", 1)[-1])
        if norm_full in req_norm or norm_last in req_norm:
            kept.append(field)

    if not kept:
        # User asked for a projection that doesn't match any actual columns.
        # Fall back to all columns rather than handing back an empty table.
        return columns, rows, requested, []

    kept_set = set(kept)
    projected_rows = [{k: v for k, v in row.items() if k in kept_set} for row in rows]
    return kept, projected_rows, requested, kept

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import Field

from api.auth import require_api_key
from api.config import settings
from api.jobs import JobStatus, create_job, get_job, update_job
from common.fusion_catalog import CATALOG, catalog_summary_for_prompt
from common.fusion_describe import compact_for_llm, fetch_schema, get_cached
from common.schemas import FusionCredentialsMixin


def _catalog_entry_for(path: str) -> dict | None:
    """Find the catalog entry whose path matches the given resource_path exactly."""
    for entry in CATALOG:
        if entry.get("path") == path:
            return entry
    return None

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/agents", tags=["query"], dependencies=[Depends(require_api_key)])


class QueryRequest(FusionCredentialsMixin):
    instruction: str
    max_rows: int = Field(default=500, ge=1, le=10000, description="Maximum rows to return in the preview/export")
    gateway_url: str | None = Field(default=None)


# ---------------------------------------------------------------------------
# Tool definition
# ---------------------------------------------------------------------------

FUSION_QUERY_TOOL = {
    "name": "fusion_query",
    "description": (
        "Execute a GET against an Oracle Fusion REST API resource and return rows to the user. "
        "The agent service stores the rows; you will only receive metadata (count, has_more). "
        "Before calling this for the first time on a resource, you MUST call fusion_describe to "
        "learn the real field names — guessing field names causes 400 errors."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "resource_path": {
                "type": "string",
                "description": "The REST resource path, e.g. '/fscmRestApi/resources/11.13.18.05/expenseReports'.",
            },
            "query_params": {
                "type": "object",
                "description": (
                    "Query parameters. Use 'q' for filter (e.g. 'Status=Submitted AND TotalAmount>5000'), "
                    "'fields' for comma-separated field list, 'orderBy' for sort (e.g. 'TotalAmount:desc'). "
                    "All values must be strings. Field names MUST come from a prior fusion_describe call."
                ),
                "additionalProperties": {"type": "string"},
            },
            "max_pages": {
                "type": "integer",
                "description": "Maximum number of pages to fetch. Default 5.",
                "minimum": 1,
                "maximum": 20,
            },
        },
        "required": ["resource_path"],
    },
}


FUSION_DESCRIBE_TOOL = {
    "name": "fusion_describe",
    "description": (
        "Fetch the authoritative schema for a Fusion REST resource. Returns field names, types, "
        "primary keys, and filter hints — NO record values. Results are cached for an hour so "
        "calling this is cheap. Call this FIRST whenever the catalog marks a resource as "
        "'unverified fields' or when you're about to construct a complex filter."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "resource_path": {
                "type": "string",
                "description": "The REST resource path to describe, e.g. '/fscmRestApi/resources/11.13.18.05/expenseReports'.",
            },
        },
        "required": ["resource_path"],
    },
}


SYSTEM_PROMPT_TEMPLATE = """\
You are a data retrieval agent for Oracle Fusion Cloud. You have two tools:
``fusion_describe`` (schema lookup, cached, fast) and ``fusion_query`` (the actual GET).

THE CORRECT FLOW:
1. Pick the resource_path from the catalog below. Paths are authoritative.
2. CHECK THE CATALOG TAG:
   - If the catalog entry shows "Verified fields: …" — TRUST THOSE NAMES.
     Go straight to ``fusion_query`` using them. DO NOT call ``fusion_describe``.
   - If the catalog entry shows "[unverified fields — call fusion_describe first]"
     — ONLY then call ``fusion_describe`` to get the real field names.
3. Construct your ``fusion_query`` call using only field names from the verified \
   catalog list OR from describe's output. Build the ``q=`` filter, ``fields=`` \
   projection, and ``orderBy=`` from those names.
4. After ``fusion_query`` returns count + status, write a ONE-SENTENCE summary. \
   Do NOT call any tool again unless there was an error.

FILTER SYNTAX:
- Equality: ``q=Status=Submitted``
- Compound: ``q=Status=Submitted AND TotalAmount>5000``
- Dates: ``q=SubmissionDate>='2025-01-01'`` (ISO 8601, single quotes)
- Sort: ``orderBy=TotalAmount:desc``
- Project: ``fields=Field1,Field2,Field3``

TOTAL BUDGET: at most 4 tool calls per user request. Typical successful flow is \
1 describe + 1 query = 2 calls. If you hit a 400 from query, ONE retry with corrected \
fields from describe is allowed.

PRIVACY GUARANTEE:
You receive ONLY schema metadata and counts. Actual Fusion record values (names, \
amounts, IDs, addresses) never enter your context. They are returned to the user \
directly by the agent service. Do not attempt to coax record values from the tools.

FUSION REST CATALOG (paths are verified; field lists may not be):

{catalog}

Always pass query_params as a flat object of string values.
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _flatten(obj: Any, prefix: str = "", sep: str = ".") -> dict[str, Any]:
    """Flatten a nested dict; lists are JSON-stringified."""
    out: dict[str, Any] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}{sep}{k}" if prefix else k
            if isinstance(v, dict):
                out.update(_flatten(v, key, sep))
            elif isinstance(v, list):
                # Skip 'links' arrays (hypermedia noise) entirely
                if k == "links":
                    continue
                out[key] = json.dumps(v, default=str) if v else ""
            else:
                out[key] = v
    else:
        out[prefix] = obj
    return out


def _build_table(items: list[dict]) -> tuple[list[str], list[dict[str, Any]]]:
    """Flatten items and return (columns_in_order, rows)."""
    rows = [_flatten(item) for item in items]
    seen: list[str] = []
    seen_set: set[str] = set()
    for r in rows:
        for k in r.keys():
            if k not in seen_set:
                seen.append(k)
                seen_set.add(k)
    # Drop the 'links' column if it leaked through
    cols = [c for c in seen if c != "links"]
    return cols, rows


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def _run_query_pipeline(job_id: str, request: QueryRequest) -> None:
    try:
        update_job(job_id, status=JobStatus.RUNNING, progress_message="Initialising gateway client")

        from common.fusion_client import create_fusion_client_from_request
        from common.gateway_client import GatewayClient

        gw_url = request.gateway_url or settings.gateway_url
        gw = GatewayClient(base_url=gw_url, api_key=settings.gateway_api_key, user_id="query-agent")

        fusion = create_fusion_client_from_request(
            fusion_base_url=request.fusion_base_url,
            fusion_username=request.fusion_username or "",
            fusion_password=request.fusion_password or "",
            fusion_auth_token=request.fusion_auth_token or "",
            read_only=True,  # query agent CANNOT write
        )
        if fusion is None:
            update_job(
                job_id,
                status=JobStatus.FAILED,
                error="No Fusion connection — set fusion_base_url + credentials in the request.",
                progress_message="Missing Fusion connection",
            )
            return

        all_items: list[dict] = []
        tool_calls_used: list[dict] = []

        def _extract_referenced_fields(params: dict[str, str]) -> set[str]:
            """Best-effort: pull field names out of fields= and q= so we can validate them."""
            referenced: set[str] = set()
            fields_csv = params.get("fields")
            if fields_csv:
                for f in fields_csv.split(","):
                    f = f.strip()
                    if f:
                        referenced.add(f)
            q = params.get("q") or ""
            # q clauses look like: Field=value or Field>='2025-01-01' or Field LIKE '...'
            # Extract anything that looks like a JavaScript-identifier on the left of an operator.
            for match in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]{1,80})\s*(?:=|>=?|<=?|<>|LIKE|NOT\s+LIKE|IN\b)", q):
                if match.upper() not in {"AND", "OR", "NOT", "IN", "LIKE"}:
                    referenced.add(match)
            order = params.get("orderBy") or ""
            for match in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]{1,80})(?::(?:asc|desc))?\b", order):
                referenced.add(match)
            return referenced

        def handle_describe(tool_input: dict) -> dict:
            path: str = (tool_input.get("resource_path") or "").strip()
            if not _FUSION_PATH_RE.match(path):
                return {"error": "invalid_resource_path", "got": path}

            # Hard block: if this resource has been verified against a live tenant,
            # return the verified fields directly and instruct the LLM NOT to call
            # describe again. Soft prompt hints alone don't reliably stop Claude
            # from over-exploring. This guarantees verified resources take the fast path.
            entry = _catalog_entry_for(path)
            if entry and entry.get("verified"):
                return {
                    "status": "use_catalog_directly",
                    "resource_path": path,
                    "verified_fields": entry.get("key_fields", []),
                    "example_filters": entry.get("filters", []),
                    "message": (
                        "This resource is VERIFIED in the catalog. Do not call fusion_describe "
                        "again for this path. Proceed directly to fusion_query using the "
                        "verified field names listed here."
                    ),
                }

            try:
                schema = fetch_schema(fusion, path)
            except Exception as exc:
                return {"error": "describe_failed", "message": str(exc), "resource_path": path}
            return compact_for_llm(schema)

        def handle_tool(tool_name: str, tool_input: dict) -> dict:
            if tool_name == "fusion_describe":
                return handle_describe(tool_input)
            if tool_name != "fusion_query":
                return {"error": f"unknown tool: {tool_name}"}

            path: str = (tool_input.get("resource_path") or "").strip()
            raw_params: dict = dict(tool_input.get("query_params") or {})
            max_pages: int = int(tool_input.get("max_pages") or 5)

            if not _FUSION_PATH_RE.match(path):
                return {
                    "error": "invalid_resource_path",
                    "message": (
                        "resource_path must look like '/fscmRestApi/resources/11.13.18.05/<resource>' "
                        "(or hcmRestApi / crmRestApi / salesApi). Got: " + repr(path)
                    ),
                }

            # Coerce all param values to strings (Claude sometimes returns ints/bools)
            params: dict[str, str] = {k: _coerce_param_value(v) for k, v in raw_params.items()}

            # Field validation: if we have a cached schema for this path, refuse any
            # field references that aren't in the schema. Saves a wasted HTTP roundtrip
            # and gives Claude a precise error to self-correct from.
            schema = get_cached(path)
            if schema is not None:
                referenced = _extract_referenced_fields(params)
                valid = set(schema["field_names"])
                unknown = sorted(referenced - valid)
                if unknown:
                    return {
                        "error": "unknown_fields",
                        "unknown_fields": unknown,
                        "valid_fields_sample": sorted(schema["field_names"])[:40],
                        "hint": "Re-issue fusion_query using only fields from the schema. Field names are case-sensitive.",
                    }

            # Always cap per-page size to 500 (Fusion's hard limit)
            try:
                limit = int(params.get("limit", "500"))
            except ValueError:
                limit = 500
            limit = min(limit, 500)

            # Safety guard against exploratory probes: if Claude asks for fewer
            # than 25 rows AND isn't doing an explicit top-N query (no orderBy,
            # no q-filter), it's probably trying to "peek" at one record to learn
            # the schema. Bump to a full page so the result is actually useful.
            # Without this, a limit=1 probe lands as the user's final "result."
            if limit < 25 and not params.get("orderBy") and not params.get("q"):
                limit = 500

            params["limit"] = str(limit)
            params.setdefault("onlyData", "true")

            collected: list[dict] = []
            try:
                offset = int(params.get("offset", "0"))
            except ValueError:
                offset = 0

            has_more = True
            pages = 0
            last_count = 0
            while has_more and pages < max_pages and len(collected) < request.max_rows:
                params["offset"] = str(offset)
                page = fusion.get(path, params=params)
                items = page.get("items", []) or []
                collected.extend(items)
                has_more = bool(page.get("hasMore"))
                last_count = page.get("count", len(items))
                offset += last_count if last_count else len(items)
                pages += 1
                update_job(job_id, progress_message=f"Fetched {len(collected)} items from {path}")
                if not items:
                    break

            # Truncate to max_rows
            if len(collected) > request.max_rows:
                collected = collected[: request.max_rows]

            all_items.extend(collected)
            tool_calls_used.append({"path": path, "params": params, "returned": len(collected), "has_more": has_more})

            # SECURITY: Never send actual Fusion record VALUES back to Claude.
            # Claude only needs to know the call succeeded, how many rows, and
            # which fields are available — enough to decide whether to refine
            # the query or stop. The values themselves stay in the agent service
            # and are returned to the user via the job result, never to the LLM.
            sample = collected[0] if collected else {}
            field_names = list(_flatten(sample).keys()) if isinstance(sample, dict) else []
            return {
                "path": path,
                "count_returned": len(collected),
                "has_more": has_more,
                "available_fields": field_names[:50],  # schema-level metadata only
            }

        update_job(job_id, progress_message="Asking Claude to plan the query")
        system_prompt = SYSTEM_PROMPT_TEMPLATE.format(catalog=catalog_summary_for_prompt())

        try:
            result = gw.send_with_tools(
                system=system_prompt,
                user_message=request.instruction,
                tools=[FUSION_DESCRIBE_TOOL, FUSION_QUERY_TOOL],
                tool_handler=handle_tool,
                on_progress=lambda m: update_job(job_id, progress_message=m),
                max_iterations=4,
            )
        finally:
            gw.close()
            fusion.close()

        summary = gw.extract_text(result["final_response"]) if result.get("final_response") else ""

        columns, rows = _build_table(all_items)

        # Deterministic column projection: if the user's prompt asks for specific
        # columns, enforce that here regardless of what Claude did with fields=.
        # This guarantees the dashboard never shows columns the user didn't ask for,
        # even if the LLM dropped the projection during a self-correction retry.
        columns, rows, requested_phrases, kept_columns = _apply_column_projection(
            request.instruction, columns, rows
        )
        projection_note = None
        if requested_phrases is not None:
            if kept_columns:
                projection_note = (
                    f"User requested columns: {requested_phrases}. "
                    f"Kept {len(kept_columns)} of the columns Fusion returned."
                )
                update_job(job_id, progress_message=f"Applied column projection: {len(kept_columns)} of original columns kept")
            else:
                projection_note = (
                    f"User requested columns: {requested_phrases}. "
                    f"None matched the columns Fusion returned — showing all columns as fallback."
                )
                update_job(job_id, progress_message="Requested columns didn't match — showing all columns")

        update_job(
            job_id,
            status=JobStatus.COMPLETED,
            progress_message=f"Done — {len(rows)} rows",
            result={
                "summary": summary,
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "tool_calls": tool_calls_used,
                "projection": projection_note,
            },
        )
    except Exception:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error=traceback.format_exc(),
            progress_message="Query failed",
        )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/query")
async def run_query(request: QueryRequest) -> dict:
    job = create_job(agent_type="query")
    thread = threading.Thread(target=_run_query_pipeline, args=(job.id, request), daemon=True)
    thread.start()
    return {"job_id": job.id, "status": job.status.value}


@router.get("/query/{job_id}/excel.xlsx")
async def download_query_excel(job_id: str) -> StreamingResponse:
    """Stream the job's tabular result as an xlsx workbook."""
    from openpyxl import Workbook

    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(status_code=409, detail=f"job is not completed (status: {job.status.value})")
    if not job.result:
        raise HTTPException(status_code=409, detail="job has no result")

    columns: list[str] = job.result.get("columns", []) or []
    rows: list[dict] = job.result.get("rows", []) or []

    wb = Workbook()
    ws = wb.active
    ws.title = "Fusion Data"

    # Header row
    ws.append(columns if columns else ["(no data)"])
    if columns:
        for col_idx in range(1, len(columns) + 1):
            ws.cell(row=1, column=col_idx).style = "Headline 3"

    # Data rows
    for row in rows:
        ws.append([_excel_cell(row.get(c)) for c in columns])

    # Best-effort column widths
    for col_idx, col in enumerate(columns, start=1):
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = min(max(12, len(col) + 2), 50)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"fusion-query-{job_id[:8]}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _excel_cell(value: Any) -> Any:
    """Coerce values that openpyxl can't serialize natively."""
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)
