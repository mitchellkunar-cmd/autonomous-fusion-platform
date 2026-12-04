"""Generate a presentation-quality SVG + PDF data-flow diagram of the
Secure AI Gateway sanitization + tokenization pipeline.

Layout rules (to keep an MD reader happy):
- Every gap between adjacent boxes is at least 70 px tall so labels have
  plenty of room and never clip into a box.
- Vertical arrow labels are placed in the CENTER of the gap (not on the
  arrow midpoint), offset right of the line.
- Long return / response arrows ride on dedicated corridors well outside
  the main column. Their labels live above the source box (empty space),
  never beside an unrelated component.
- Side-channel labels (Token Mapper ↔ Redis etc.) are placed above their
  horizontal lines with enough offset that the line never crosses the text.
- All sub-cells have height that leaves a margin around their content.
- Bounding-box overlap is checked before SVG is emitted.

Outputs:
    docs/dataflow-gateway.svg
    docs/dataflow-gateway.pdf
    ./out/dataflow-gateway.svg
    ./out/dataflow-gateway.pdf
"""

from __future__ import annotations

import shutil
from pathlib import Path
from xml.sax.saxutils import escape

# ---------------------------------------------------------------------------
# Canvas
# ---------------------------------------------------------------------------
W, H = 2100, 2600

# Center column
CX = 1050
COL_W = 760
COL_X = CX - COL_W // 2
COL_RIGHT = CX + COL_W // 2

# Return-arrow corridors well outside the main column so they NEVER cross boxes
RETURN_X_LEFT = COL_X - 220
RESP_X_RIGHT = COL_RIGHT + 150

# Side-channel boxes — moved further out so labels between them and Agent have room
SIDE_LEFT_X = 40
SIDE_LEFT_W = 340
SIDE_RIGHT_X = COL_RIGHT + 310
SIDE_RIGHT_W = 360

# Colors
C_RED = "#c0392b"
C_AMBER = "#e67e22"
C_GREEN = "#27ae60"
C_BLUE = "#2c5282"
C_NEUTRAL = "#555"
C_BG_GATEWAY = "#f5f8fc"
C_BG_USER = "#fdf6e3"
C_BG_EXT = "#fef0f0"
C_BG_STORE = "#eaf6ed"
C_BORDER = "#2c3e50"

# ---------------------------------------------------------------------------
# Y positions. Generous gaps between every adjacent pair of boxes.
# ---------------------------------------------------------------------------
Y_TITLE = 40
Y_USER = 130
Y_USER_H = 90
Y_DASHBOARD = 300              # gap from user = 80
Y_DASHBOARD_H = 90
Y_AGENT = 470                  # gap from dashboard = 80
Y_AGENT_H = 130

Y_GATEWAY_TOP = 700            # gap from agent = 100 (so arrow-3 label fits above gateway title)
Y_PROXY = 810                  # 110px reserved for gateway header (title + spacing)
Y_PROXY_H = 100

Y_SANITIZER = 990              # gap from proxy = 80
Y_SANITIZER_H = 250
Y_SAN_SUB = Y_SANITIZER + 70
Y_SAN_SUB_H = 170

Y_TOKEN = 1320                 # gap from sanitizer = 80
Y_TOKEN_H = 110

Y_POLICY = 1510                # gap from token = 80
Y_POLICY_H = 250
Y_POL_SUB = Y_POLICY + 70
Y_POL_SUB_H = 160

Y_AUDIT = 1840                 # gap from policy = 80
Y_AUDIT_H = 110

Y_DECISION = 2030              # gap from audit = 80
Y_DECISION_H = 100

Y_GATEWAY_BOTTOM = Y_DECISION + Y_DECISION_H + 40

Y_ANTHROPIC = Y_GATEWAY_BOTTOM + 90
Y_ANTHROPIC_H = 130

Y_ANNOTATION = Y_ANTHROPIC + Y_ANTHROPIC_H + 80
Y_ANNOT_H = 90

Y_LEGEND = Y_ANNOTATION + Y_ANNOT_H + 70

# ---------------------------------------------------------------------------
# Boxes
# ---------------------------------------------------------------------------
BOXES: list[dict] = [
    # Main column
    {"id": "user",      "x": COL_X, "y": Y_USER,      "w": COL_W, "h": Y_USER_H, "fill": C_BG_USER,
     "title": "User (Browser)",
     "subtitle": "Types natural-language prompt — may include emails, IDs, PII"},
    {"id": "dashboard", "x": COL_X, "y": Y_DASHBOARD, "w": COL_W, "h": Y_DASHBOARD_H, "fill": C_BG_USER,
     "title": "Dashboard (Next.js)",
     "subtitle": "Forwards the prompt and per-session Fusion credentials to the Agent"},
    {"id": "agent",     "x": COL_X, "y": Y_AGENT,     "w": COL_W, "h": Y_AGENT_H, "fill": C_BG_USER,
     "title": "Agent Service (Python / FastAPI)",
     "subtitle": "Orchestrator. Talks to Gateway for LLM access,",
     "extra": "talks to Fusion DIRECTLY with real values."},

    # Gateway outer
    {"id": "gateway",   "x": COL_X - 60, "y": Y_GATEWAY_TOP,
     "w": COL_W + 120, "h": Y_GATEWAY_BOTTOM - Y_GATEWAY_TOP,
     "fill": C_BG_GATEWAY,
     "title": "SECURE AI GATEWAY  (Go reverse proxy — every AI call routes through here)",
     "subtitle": "",
     "is_container": True},

    # Inspection unit — visually groups Sanitization Engine, Token Mapper, and Policy Engine.
    # These three share state: the Policy Engine consumes PII metadata produced by the Sanitizer.
    # Placed AFTER the gateway container so it renders on top of the gateway bg, but BEFORE
    # the inner boxes so the inner detail is still visible on top of it.
    {"id": "inspection", "x": COL_X - 25, "y": Y_SANITIZER - 70,
     "w": COL_W + 50,
     "h": (Y_POLICY + Y_POLICY_H + 30) - (Y_SANITIZER - 70),
     "fill": "#f0eef9",
     "title": "INSPECTION UNIT  —  detect · tokenize · evaluate (three stages, one tightly-coupled pass)",
     "subtitle": "The Policy Engine consumes the Sanitizer's detection metadata. These run sequentially but share state.",
     "is_container": True,
     "border": "#6b4ea3",
     "border_dasharray": "10,6"},

    {"id": "proxy",     "x": COL_X, "y": Y_PROXY,     "w": COL_W, "h": Y_PROXY_H, "fill": "#ffffff",
     "title": "1. Proxy Core",
     "subtitle": "Accepts request from Agent. Verifies bearer token. Passes payload downward."},

    {"id": "sanitizer", "x": COL_X, "y": Y_SANITIZER, "w": COL_W, "h": Y_SANITIZER_H, "fill": "#ffffff",
     "title": "2. Sanitization Engine — three strategies run in parallel",
     "subtitle": "",
     "is_container": True},
    {"id": "san_a", "x": COL_X + 25,
     "y": Y_SAN_SUB, "w": (COL_W - 100) // 3, "h": Y_SAN_SUB_H, "fill": "#fff8e7",
     "title": "Pattern Matchers", "subtitle": "Regex catalog",
     "extra": "SSN · credit card · email\nphone · Oracle Object ID\nIP · API key · AWS key\nprivate key · employee ID"},
    {"id": "san_b", "x": COL_X + 37 + (COL_W - 100) // 3,
     "y": Y_SAN_SUB, "w": (COL_W - 100) // 3, "h": Y_SAN_SUB_H, "fill": "#fff8e7",
     "title": "Custom Dictionary", "subtitle": "Per-tenant terms",
     "extra": "Project codenames\nContract numbers\nClient-specific acronyms\nConfigurable per engagement"},
    {"id": "san_c", "x": COL_X + 49 + 2 * (COL_W - 100) // 3,
     "y": Y_SAN_SUB, "w": (COL_W - 100) // 3, "h": Y_SAN_SUB_H, "fill": "#fff8e7",
     "title": "Oracle Fusion-aware", "subtitle": "Domain patterns",
     "extra": "Fast Formula syntax\nFBDI fields · OIC URLs\n/fscmRestApi paths\nOTBI subject areas"},

    {"id": "tokenmap",  "x": COL_X, "y": Y_TOKEN,     "w": COL_W, "h": Y_TOKEN_H, "fill": "#ffffff",
     "title": "3. Token Mapper",
     "subtitle": "Replace every detection with an opaque session-scoped token",
     "extra": "Mapping (token ↔ original) held in Redis, in-memory only — never written to disk"},

    {"id": "policy",    "x": COL_X, "y": Y_POLICY,    "w": COL_W, "h": Y_POLICY_H, "fill": "#ffffff",
     "title": "4. Policy Engine (OPA + Rego)",
     "subtitle": "Evaluates sanitized payload against deny + warn rule sets — hot-reloadable",
     "is_container": True},
    {"id": "pol_a", "x": COL_X + 25,
     "y": Y_POL_SUB, "w": (COL_W - 110) // 4, "h": Y_POL_SUB_H, "fill": "#eaf3ff",
     "title": "deny_max_pii", "subtitle": "Hard block",
     "extra": ">500 PII items\nper request"},
    {"id": "pol_b", "x": COL_X + 37 + (COL_W - 110) // 4,
     "y": Y_POL_SUB, "w": (COL_W - 110) // 4, "h": Y_POL_SUB_H, "fill": "#eaf3ff",
     "title": "deny_compensation", "subtitle": "Hard block",
     "extra": "salary · bonus\npay rate · wage"},
    {"id": "pol_c", "x": COL_X + 49 + 2 * (COL_W - 110) // 4,
     "y": Y_POL_SUB, "w": (COL_W - 110) // 4, "h": Y_POL_SUB_H, "fill": "#eaf3ff",
     "title": "deny_token_quota", "subtitle": "Hard block",
     "extra": "per-user\ndaily token cap"},
    {"id": "pol_d", "x": COL_X + 61 + 3 * (COL_W - 110) // 4,
     "y": Y_POL_SUB, "w": (COL_W - 110) // 4, "h": Y_POL_SUB_H, "fill": "#fff7e8",
     "title": "warn_* rules", "subtitle": "Sanitize-and-forward",
     "extra": "credentials\nsecurity keywords"},

    {"id": "audit",     "x": COL_X, "y": Y_AUDIT,     "w": COL_W, "h": Y_AUDIT_H, "fill": "#ffffff",
     "title": "5. Audit Logger",
     "subtitle": "Records hashed original, sanitized prompt, masking actions,",
     "extra": "policy result, tokens in/out, latency"},

    {"id": "decision",  "x": COL_X, "y": Y_DECISION,  "w": COL_W, "h": Y_DECISION_H, "fill": "#fafafa",
     "title": "6. Decision routing",
     "subtitle": "DENY → return 403 with structured reason",
     "extra": "ALLOW → forward sanitized payload to Anthropic"},

    {"id": "anthropic", "x": COL_X, "y": Y_ANTHROPIC, "w": COL_W, "h": Y_ANTHROPIC_H, "fill": C_BG_EXT,
     "title": "Anthropic API (Claude — public LLM)",
     "subtitle": "Sees ONLY the sanitized payload with opaque tokens.",
     "extra": "NEVER sees: raw record values or the token ↔ original mapping.",
     "border": C_RED},

    # Side panels
    {"id": "fusion", "x": SIDE_LEFT_X, "y": Y_AGENT,
     "w": SIDE_LEFT_W, "h": Y_AGENT_H, "fill": C_BG_EXT,
     "title": "Oracle Fusion REST",
     "subtitle": "Real record values — the DATA path.",
     "extra": "Reached directly by Agent.\nNEVER via the Gateway.\nNEVER sent to Claude.",
     "border": C_GREEN},
    {"id": "redis", "x": SIDE_RIGHT_X, "y": Y_TOKEN,
     "w": SIDE_RIGHT_W, "h": Y_TOKEN_H, "fill": C_BG_STORE,
     "title": "Redis (token store)",
     "subtitle": "In-memory · session-scoped",
     "extra": "Wiped on session close.\nNever persisted to disk.",
     "border": C_GREEN},
    {"id": "auditstore", "x": SIDE_RIGHT_X, "y": Y_AUDIT,
     "w": SIDE_RIGHT_W, "h": Y_AUDIT_H, "fill": C_BG_STORE,
     "title": "Audit Log Store",
     "subtitle": "Structured · append-only",
     "extra": "SOC 2 / ISO 27001 evidence as a byproduct.",
     "border": C_BLUE},
]

BOX_BY_ID = {b["id"]: b for b in BOXES}


# ---------------------------------------------------------------------------
# Helpers to compute box edge points
# ---------------------------------------------------------------------------
def _bottom(box_id: str) -> tuple[int, int]:
    b = BOX_BY_ID[box_id]
    return (b["x"] + b["w"] // 2, b["y"] + b["h"])


def _top(box_id: str) -> tuple[int, int]:
    b = BOX_BY_ID[box_id]
    return (b["x"] + b["w"] // 2, b["y"])


def _left(box_id: str, y_offset: int = 0) -> tuple[int, int]:
    b = BOX_BY_ID[box_id]
    return (b["x"], b["y"] + b["h"] // 2 + y_offset)


def _right(box_id: str, y_offset: int = 0) -> tuple[int, int]:
    b = BOX_BY_ID[box_id]
    return (b["x"] + b["w"], b["y"] + b["h"] // 2 + y_offset)


# ---------------------------------------------------------------------------
# Arrows
# Strategy for labels:
# - For VERTICAL arrows in the main column, the label x is offset to the right
#   of the line by 22 px, and the y is the GAP CENTER (midpoint of the empty
#   space between the two boxes). This guarantees no overlap with either box.
# - For SIDE-channel horizontal arrows, label y is ABOVE the line by 16 px,
#   in clear space.
# - For LONG return arrows, label sits above the source box at the top of
#   the vertical corridor — empty space, no overlap.
# ---------------------------------------------------------------------------

ARROWS: list[dict] = [
    {"label": "1. type prompt", "color": C_RED,
     "points": [_bottom("user"), _top("dashboard")],
     "label_style": "vertical-gap"},
    {"label": "2. POST /v1/agents/query  (raw — may contain PII)", "color": C_RED,
     "points": [_bottom("dashboard"), _top("agent")],
     "label_style": "vertical-gap"},
    {"label": "3. LLM request enters Gateway", "color": C_RED,
     "points": [_bottom("agent"), _top("proxy")],
     "label_style": "above-container", "container_id": "gateway"},
    {"label": "4. hand off for scrubbing", "color": C_NEUTRAL,
     "points": [_bottom("proxy"), _top("sanitizer")],
     "label_style": "vertical-gap"},
    {"label": "5. detections → tokens", "color": C_AMBER,
     "points": [_bottom("sanitizer"), _top("tokenmap")],
     "label_style": "vertical-gap"},
    {"label": "6. sanitized payload", "color": C_GREEN,
     "points": [_bottom("tokenmap"), _top("policy")],
     "label_style": "vertical-gap"},
    {"label": "7. decision + evidence", "color": C_NEUTRAL,
     "points": [_bottom("policy"), _top("audit")],
     "label_style": "vertical-gap"},
    {"label": "8. emit audit entry", "color": C_NEUTRAL,
     "points": [_bottom("audit"), _top("decision")],
     "label_style": "vertical-gap"},
    {"label": "9. ALLOW → forward (tokens only)", "color": C_GREEN,
     "points": [_bottom("decision"), _top("anthropic")],
     "label_style": "vertical-gap"},

    # Response back up: Anthropic → Token Mapper via right-side corridor.
    # Label placed at TOP of the corridor, well above the horizontal segment.
    {"label": "10. response back (tokens still in place)", "color": C_BLUE,
     "points": [_right("anthropic"), (RESP_X_RIGHT, _right("anthropic")[1]),
                (RESP_X_RIGHT, _right("tokenmap")[1] + 35),
                (_right("tokenmap")[0], _right("tokenmap")[1] + 35)],
     "label_style": "corridor-top-right"},

    # DENY 403 or restored response back to Agent — LEFT corridor.
    {"label": "11. restored / 403 → Agent",
     "color": C_BLUE,
     "points": [_left("decision"), (RETURN_X_LEFT, _left("decision")[1]),
                (RETURN_X_LEFT, _left("agent", y_offset=25)[1]),
                _left("agent", y_offset=25)],
     "label_style": "corridor-top-left"},

    # Token Mapper ↔ Redis
    {"label": "store / lookup mapping", "color": C_GREEN, "dashed": True,
     "points": [_right("tokenmap"), _left("redis")],
     "label_style": "horizontal-above"},

    # Audit Logger → Audit Store
    {"label": "persist log", "color": C_BLUE, "dashed": True,
     "points": [_right("audit"), _left("auditstore")],
     "label_style": "horizontal-above"},

    # Agent ↔ Fusion (side channel, not via Gateway)
    {"label": "12. Fusion call (real values)", "color": C_GREEN,
     "points": [_left("agent", y_offset=-32), _right("fusion", y_offset=-32)],
     "label_style": "horizontal-above"},
    {"label": "13. records → user (Claude never sees)", "color": C_GREEN,
     "points": [_right("fusion", y_offset=32), _left("agent", y_offset=32)],
     "label_style": "horizontal-below"},
]


# ---------------------------------------------------------------------------
# Annotations
# ---------------------------------------------------------------------------
ANNOTATIONS: list[dict] = [
    {"x": COL_X - 60, "y": Y_ANNOTATION, "w": COL_W + 120, "h": Y_ANNOT_H,
     "text": "What Claude actually receives: sanitized prompt + opaque tokens.\n"
             "What Claude NEVER receives: Fusion record values · the token ↔ original mapping.",
     "fill": "#fee", "border": C_RED},
]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def validate_no_overlap():
    leaves = [b for b in BOXES if not b.get("is_container")]
    for i, a in enumerate(leaves):
        for b in leaves[i + 1:]:
            ax1, ay1, ax2, ay2 = a["x"], a["y"], a["x"] + a["w"], a["y"] + a["h"]
            bx1, by1, bx2, by2 = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]
            a_inside_b = ax1 >= bx1 and ay1 >= by1 and ax2 <= bx2 and ay2 <= by2
            b_inside_a = bx1 >= ax1 and by1 >= ay1 and bx2 <= ax2 and by2 <= ay2
            if a_inside_b or b_inside_a:
                continue
            overlap = not (ax2 <= bx1 or bx2 <= ax1 or ay2 <= by1 or by2 <= ay1)
            if overlap:
                raise RuntimeError(f"Box overlap: {a['id']} <-> {b['id']}")


# ---------------------------------------------------------------------------
# SVG emission
# ---------------------------------------------------------------------------
def svg_box(b: dict) -> str:
    border = b.get("border", C_BORDER)
    stroke_width = 2.8 if b.get("is_container") else 1.6
    if b.get("border_dasharray"):
        stroke_width = 3.0
        dash_attr = f' stroke-dasharray="{b["border_dasharray"]}"'
    else:
        dash_attr = ""
    parts = [
        f'<rect x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" '
        f'rx="9" ry="9" fill="{b["fill"]}" stroke="{border}" stroke-width="{stroke_width}"{dash_attr}/>'
    ]
    title_y = b["y"] + 26
    parts.append(
        f'<text x="{b["x"]+b["w"]/2}" y="{title_y}" text-anchor="middle" '
        f'font-size="15" font-weight="bold" fill="{C_BORDER}">{escape(b["title"])}</text>'
    )
    sub_y = title_y + 22
    if b.get("subtitle"):
        parts.append(
            f'<text x="{b["x"]+b["w"]/2}" y="{sub_y}" text-anchor="middle" '
            f'font-size="13" fill="#555">{escape(b["subtitle"])}</text>'
        )
    if b.get("extra"):
        lines = b["extra"].split("\n")
        start_y = sub_y + 22 if b.get("subtitle") else title_y + 24
        for i, line in enumerate(lines):
            parts.append(
                f'<text x="{b["x"]+b["w"]/2}" y="{start_y + i*18}" text-anchor="middle" '
                f'font-size="12" fill="#666">{escape(line)}</text>'
            )
    return "\n".join(parts)


def _label_position(pts, style: str, container_id: str | None = None) -> tuple[float, float, str]:
    """Return (x, y, text-anchor) given the arrow points and label style."""
    if style == "vertical-gap":
        # vertical arrow: pts = [(x, y1), (x, y2)] with y2 > y1
        x = pts[0][0]
        y_mid = (pts[0][1] + pts[-1][1]) / 2
        return (x + 26, y_mid + 5, "start")
    if style == "above-container":
        # Label sits between the source box (above the container) and the
        # container's top border — in empty space, clear of the container title.
        x = pts[0][0]
        src_bottom_y = pts[0][1]
        container = BOX_BY_ID.get(container_id) if container_id else None
        if container is not None:
            container_top = container["y"]
            label_y = (src_bottom_y + container_top) / 2 + 5
        else:
            label_y = pts[0][1] + 30
        return (x + 26, label_y, "start")
    if style == "horizontal-above":
        x_mid = (pts[0][0] + pts[-1][0]) / 2
        y = pts[0][1]
        return (x_mid, y - 22, "middle")
    if style == "horizontal-below":
        x_mid = (pts[0][0] + pts[-1][0]) / 2
        y = pts[0][1]
        return (x_mid, y + 32, "middle")
    if style == "corridor-top-right":
        top_y = min(p[1] for p in pts)
        from collections import Counter
        xs = [p[0] for p in pts]
        corridor_x = Counter(xs).most_common(1)[0][0]
        return (corridor_x + 22, top_y - 18, "start")
    if style == "corridor-top-left":
        top_y = min(p[1] for p in pts)
        from collections import Counter
        xs = [p[0] for p in pts]
        corridor_x = Counter(xs).most_common(1)[0][0]
        return (corridor_x - 16, top_y - 18, "end")
    # Default
    mx = (pts[0][0] + pts[-1][0]) / 2
    my = (pts[0][1] + pts[-1][1]) / 2
    return (mx + 22, my - 10, "start")


def svg_arrow(arrow: dict) -> str:
    pts = arrow["points"]
    color = arrow.get("color", C_NEUTRAL)
    dashed = arrow.get("dashed", False)
    dash_attr = ' stroke-dasharray="7,5"' if dashed else ""
    path = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    parts = [
        f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.6"{dash_attr} '
        f'marker-end="url(#arrow-{_marker_key(color)})"/>'
    ]
    if arrow.get("label"):
        lx, ly, anchor = _label_position(
            pts, arrow.get("label_style", "default"), arrow.get("container_id"))
        parts.append(
            f'<text x="{lx}" y="{ly}" text-anchor="{anchor}" font-size="13" '
            f'fill="{color}" font-weight="600">{escape(arrow["label"])}</text>'
        )
    return "\n".join(parts)


def _marker_key(color: str) -> str:
    return {
        C_RED: "red",
        C_GREEN: "green",
        C_BLUE: "blue",
        C_AMBER: "amber",
    }.get(color, "neutral")


def svg_annotation(a: dict) -> str:
    lines = a["text"].split("\n")
    parts = [
        f'<rect x="{a["x"]}" y="{a["y"]}" width="{a["w"]}" height="{a["h"]}" '
        f'rx="7" ry="7" fill="{a["fill"]}" stroke="{a["border"]}" stroke-width="1.2" stroke-dasharray="5,3"/>'
    ]
    for i, line in enumerate(lines):
        parts.append(
            f'<text x="{a["x"]+a["w"]/2}" y="{a["y"]+30+i*22}" text-anchor="middle" '
            f'font-size="14" fill="#333" font-weight="600">{escape(line)}</text>'
        )
    return "\n".join(parts)


def build_svg() -> str:
    validate_no_overlap()

    markers = """
    <defs>
      <marker id="arrow-neutral" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
        <path d="M0,0 L10,5 L0,10 Z" fill="#555"/>
      </marker>
      <marker id="arrow-red" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
        <path d="M0,0 L10,5 L0,10 Z" fill="#c0392b"/>
      </marker>
      <marker id="arrow-green" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
        <path d="M0,0 L10,5 L0,10 Z" fill="#27ae60"/>
      </marker>
      <marker id="arrow-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
        <path d="M0,0 L10,5 L0,10 Z" fill="#2c5282"/>
      </marker>
      <marker id="arrow-amber" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">
        <path d="M0,0 L10,5 L0,10 Z" fill="#e67e22"/>
      </marker>
    </defs>
    """

    title = (
        f'<text x="{W/2}" y="{Y_TITLE + 36}" text-anchor="middle" font-size="30" font-weight="bold" fill="#1a1a1a">'
        'Secure AI Gateway — Sanitization &amp; Tokenization Data Flow</text>'
        f'<text x="{W/2}" y="{Y_TITLE + 68}" text-anchor="middle" font-size="16" fill="#666">'
        'How sensitive data is detected, tokenized, evaluated, and either forwarded or refused'
        '</text>'
    )

    # Legend
    legend_items = [
        (C_RED, "raw / sensitive"),
        (C_AMBER, "tokenized"),
        (C_GREEN, "sanitized / safe"),
        (C_BLUE, "response / restored"),
        (C_NEUTRAL, "control flow"),
    ]
    legend_parts = []
    xc = 220
    for color, label in legend_items:
        legend_parts.append(
            f'<line x1="{xc}" y1="{Y_LEGEND-6}" x2="{xc+60}" y2="{Y_LEGEND-6}" stroke="{color}" stroke-width="3.5"/>'
        )
        legend_parts.append(
            f'<text x="{xc+70}" y="{Y_LEGEND}" font-size="14" fill="#333">{label}</text>'
        )
        xc += 70 + len(label) * 9 + 90

    boxes_svg = "\n".join(svg_box(b) for b in BOXES)
    arrows_svg = "\n".join(svg_arrow(a) for a in ARROWS)
    annots_svg = "\n".join(svg_annotation(a) for a in ANNOTATIONS)

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"
     font-family="Calibri, Segoe UI, Arial, sans-serif">
  <rect width="100%" height="100%" fill="#ffffff"/>
  {markers}
  {title}
  {boxes_svg}
  {annots_svg}
  {arrows_svg}
  {"".join(legend_parts)}
</svg>
'''


def svg_to_pdf(svg_path: Path, pdf_path: Path):
    from svglib.svglib import svg2rlg
    from reportlab.graphics import renderPDF

    drawing = svg2rlg(str(svg_path))
    if drawing is None:
        raise RuntimeError(f"svglib failed to parse {svg_path}")
    renderPDF.drawToFile(drawing, str(pdf_path))


def main():
    docs = Path(__file__).parent
    downloads = Path("./out")

    svg_path_project = docs / "dataflow-gateway.svg"
    pdf_path_project = docs / "dataflow-gateway.pdf"
    svg_path_downloads = downloads / "dataflow-gateway.svg"
    pdf_path_downloads = downloads / "dataflow-gateway.pdf"

    svg = build_svg()
    svg_path_project.write_text(svg, encoding="utf-8")
    shutil.copyfile(svg_path_project, svg_path_downloads)

    svg_to_pdf(svg_path_project, pdf_path_project)
    shutil.copyfile(pdf_path_project, pdf_path_downloads)

    print(f"Wrote {svg_path_project}")
    print(f"Wrote {pdf_path_project}")
    print(f"Wrote {svg_path_downloads}")
    print(f"Wrote {pdf_path_downloads}")


if __name__ == "__main__":
    main()
